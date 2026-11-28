"""Olay üretici: yeni fotoğrafı eskisiyle karşılaştırır, olayları yazar, fotoğrafı günceller.

Kullanım:  python -m briefing.uretici          (tüm oyuncular; haftalık taramanın sonunda da çalışır)
"""

import dataclasses
import json
import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from psycopg2.extras import execute_values

from briefing.fotograf import fotograf_yaz, fotograflar, onceki_fotograflar
from briefing.kurallar import olaylar
from features.injury_types import normalize_injury


logger = logging.getLogger(__name__)

GUVENLIK_ORAN = 0.20         # bir çalıştırmada bu orandan fazlası pasifleşir / kulüp değiştirirse kaynak bozuk
GUVENLIK_EN_AZ = 10          # bu kadardan az oyuncu karşılaştırıldıysa kontrol yapılmaz
GUVENLIK_ALANI = {"inactive": "is_active", "club_change": "club_id"}
TRANSFER_GUN = 60            # kulüp değişikliğine bonservis eklenirken bakılan son transfer kaydı

try:
    YEREL_SAAT = ZoneInfo("Europe/Istanbul")
except ZoneInfoNotFoundError:   # tzdata yoksa: Türkiye 2016'dan beri sabit UTC+3
    YEREL_SAAT = timezone(timedelta(hours=3))


def _guvenlik(bulunan, karsilastirilan):
    """Şüpheli çok sayıda üretilen türler (kaynak sayfası boş/bozuk gelmiş olabilir)."""

    if karsilastirilan < GUVENLIK_EN_AZ:
        return []
    return [tur for tur in GUVENLIK_ALANI
            if sum(any(o.type == tur for o in liste) for liste in bulunan.values()) > GUVENLIK_ORAN * karsilastirilan]


def _kulup_ayrintisi(cur, pid, olay, bugun):
    cur.execute("SELECT id, name FROM core.clubs WHERE id = ANY(%s);",
                ([olay.details["from_club_id"], olay.details["to_club_id"]],))
    adlar = dict(cur.fetchall())
    cur.execute(
        "SELECT fee_eur FROM core.player_transfers WHERE player_id = %s AND date >= %s ORDER BY date DESC LIMIT 1;",
        (pid, bugun - timedelta(days=TRANSFER_GUN)),
    )
    transfer = cur.fetchone()
    return {**olay.details, "from_club": adlar.get(olay.details["from_club_id"]),
            "to_club": adlar.get(olay.details["to_club_id"]), "fee_eur": transfer[0] if transfer else None}


def _donen_sakatliklar(cur, idler):
    """Daha önce "döndü" yazılmış sakatlıklar: {oyuncu: {injury_key: o anki tahmini dönüş}}."""

    cur.execute(
        """
        SELECT player_id, details->>'key', details->>'until' FROM hesap.player_events
        WHERE type = 'injury_return' AND details ? 'key' AND player_id = ANY(%s);
        """,
        (idler,),
    )
    sonuc = {}
    for pid, anahtar, bitis in cur.fetchall():
        sonuc.setdefault(pid, {})[anahtar] = bitis
    return sonuc


def _yerel_gun(an):
    """Zamanı fotoğraf günleriyle (taken_on, Türkiye saatiyle date.today()) aynı takvime çevirir."""

    if not isinstance(an, datetime):
        return an
    if an.tzinfo is not None:
        an = an.astimezone(YEREL_SAAT)
    return an.date()


def _yeni_fotograflilar(eski, atla_yeni_tarih):
    """Fotoğrafı haftalık tarama günü ya da sonrasında çekilmiş oyuncular. Bunlar sunucudaki günlük
    güncellemeyle çekilmiş olabilir; daha eski tarama verisiyle karşılaştırılırsa sahte olay çıkar.
    Tarama günüyle aynı gün de atlanır (hangisinin önce olduğu bilinmez; atlamak güvenli taraftır)."""

    if atla_yeni_tarih is None:
        return set()
    sinir = _yerel_gun(atla_yeni_tarih)
    return {pid for pid, f in eski.items() if f.taken_on >= sinir}


def uret(conn, oyuncu_idleri=None, bugun=None, atla_yeni_tarih=None):
    """atla_yeni_tarih (datetime | None): verilirse fotoğrafı bu günde ya da sonra çekilmiş oyuncular
    (gün Europe/Istanbul saatiyle) bu turda karşılaştırılmaz ve fotoğrafları güncellenmez."""

    bugun = bugun or date.today()

    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext('briefing:uret'));")
        yeni = fotograflar(cur, oyuncu_idleri, bugun)
        eski = onceki_fotograflar(cur, list(yeni))

        atlanan_oyuncu = _yeni_fotograflilar(eski, atla_yeni_tarih)
        for pid in atlanan_oyuncu:
            del yeni[pid], eski[pid]
        if atlanan_oyuncu:
            logger.info("Fotoğrafı tarama gününden eski olmayan %d oyuncu bu turda atlandı", len(atlanan_oyuncu))

        donen = _donen_sakatliklar(cur, list(eski))
        bulunan = {pid: olaylar(eski[pid], f, bugun, donen.get(pid)) for pid, f in yeni.items() if pid in eski}
        atlanan = _guvenlik(bulunan, len(bulunan))

        if atlanan:
            logger.warning("Güvenlik kontrolü: %s olayları bu çalıştırmada yazılmadı (%s oyuncu karşılaştırıldı)",
                           ", ".join(atlanan), len(bulunan))
            for pid, liste in bulunan.items():
                if any(o.type in atlanan for o in liste):
                    alanlar = {GUVENLIK_ALANI[t]: getattr(eski[pid], GUVENLIK_ALANI[t]) for t in atlanan}
                    yeni[pid] = dataclasses.replace(yeni[pid], **alanlar)
                bulunan[pid] = [o for o in liste if o.type not in atlanan]

        satirlar = []
        for pid, liste in bulunan.items():
            for o in liste:
                ayrinti = _kulup_ayrintisi(cur, pid, o, bugun) if o.type == "club_change" else o.details
                if o.type.startswith("injury_") and "injury_raw" in ayrinti:
                    bolge, tur = normalize_injury(ayrinti["injury_raw"])
                    ayrinti = {**ayrinti, "body_part": bolge, "category": tur}
                satirlar.append((pid, o.type, o.happened_on, json.dumps(ayrinti, ensure_ascii=False),
                                 f"{pid}:{o.dedup_key}"))

        yazilan = 0
        if satirlar:
            yazilan = len(execute_values(
                cur,
                """
                INSERT INTO hesap.player_events (player_id, type, happened_on, details, dedup_key) VALUES %s
                ON CONFLICT (dedup_key) DO NOTHING RETURNING id;
                """,
                satirlar, fetch=True,
            ))

        fotograf_yaz(cur, yeni)

    conn.commit()
    return {"karsilastirilan": len(bulunan), "yeni_fotograf": len(yeni) - len(bulunan), "olay": yazilan,
            "atlanan_turler": atlanan, "atlanan_oyuncu": len(atlanan_oyuncu)}


if __name__ == "__main__":
    from db import get_connection

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    baglanti = get_connection()
    try:
        print(uret(baglanti))
    finally:
        baglanti.close()
