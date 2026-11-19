"""Akıllı sakatlık taraması: her hafta hangi oyuncuların sakatlık geçmişi yeniden indirilecek?

Her oyuncunun sayfasını her hafta indirmek ~11 saat sürüyordu. Bunun yerine yalnız değişmiş
olması muhtemel oyuncular indirilir (bkz. docs/superpowers/specs/2026-11-19-akilli-sakatlik-taramasi-design.md):

  1. fotmob     — son 14 günün maçlarında FotMob'da "sakat" görünenler
  2. tm_listesi — Transfermarkt'ın lig "sakat oyuncular" listesine yeni girenler ya da dönüş tarihi değişenler
  3. acik       — bizde açık sakatlığı olup listeden çıkanlar (iyileşti → bitiş tarihini yakalamak için);
                  liste alınamazsa bütün açık sakatlıklar
  4. yeni       — hiç kontrol edilmemiş (kadroya yeni gelen)
  5. sirali     — kalanlardan en uzun süredir bakılmamış olanlar, kadronun 1/12'si kadar
"""

import math
from datetime import timedelta

import pandas as pd

from db import get_connection
from ingest.leagues import LEAGUES
from ingest.parquet_store import latest_snapshot


KOTA_BOLEN = 12
FOTMOB_PENCERE_GUN = 14


def acik_sakatliklar(onceki, bugun):
    """Önceki sakatlık görüntüsünde bitişi boş ya da bugünden sonra olan oyuncular."""

    if onceki is None or onceki.empty or "date_until" not in onceki.columns:
        return set()

    bitis = pd.to_datetime(onceki["date_until"], errors="coerce")
    acik = bitis.isna() | (bitis > pd.Timestamp(bugun))

    return {int(i) for i in onceki.loc[acik, "player_tm_id"]}


def _acik_donusler(onceki, bugun):
    """{tm_id: {açık kayıtların bitiş tarihleri (boşsa None)}}"""

    if onceki is None or onceki.empty or "date_until" not in onceki.columns:
        return {}

    bitis = pd.to_datetime(onceki["date_until"], errors="coerce")
    acik = bitis.isna() | (bitis > pd.Timestamp(bugun))
    donusler = {}

    for tm_id, b in zip(onceki.loc[acik, "player_tm_id"], bitis[acik]):
        donusler.setdefault(int(tm_id), set()).add(None if pd.isna(b) else b.date())

    return donusler


def tm_liste_isaretleri(onceki, liste, bugun):
    """TM sakat listesi ({tm_id: dönüş}) ile bizdeki açık kayıtlar → (yeni ya da değişen, iyileşen)."""

    acik = _acik_donusler(onceki, bugun)
    # Oyuncu sayfası süren sakatlığın bitişini boş yazar, liste tahmini dönüşü verir: bizde bitiş boşsa
    # aynı sakatlık sürüyor sayılır. Bizde tarih varsa ve liste başka tarih diyorsa değişmiştir.
    yeni = {i for i, donus in liste.items()
            if i not in acik or (None not in acik[i] and donus not in acik[i])}
    iyilesen = set(acik) - set(liste)

    return yeni, iyilesen


def secilecekler(kadro, isaretler, kontroller, kota_bolen=KOTA_BOLEN):
    """Kadro + işaretler + son kontrol tarihleri → {tm_id: neden}.

    İşaretler sözlüğün sırasıyla öncelik alır; sonra 'yeni', sonra en eski kontrol önce 'sirali'.
    """

    kadro_kumesi = set(kadro)
    secim = {}

    for neden, kimlikler in isaretler.items():
        for tm_id in sorted(kimlikler & kadro_kumesi):
            secim.setdefault(tm_id, neden)

    for tm_id in kadro:
        if tm_id not in kontroller:
            secim.setdefault(tm_id, "yeni")

    kalanlar = sorted((kontroller[i], i) for i in kadro_kumesi if i not in secim)

    for _, tm_id in kalanlar[:math.ceil(len(kadro_kumesi) / kota_bolen)]:
        secim[tm_id] = "sirali"

    return secim


def fotmob_sakat_fotmob_idleri(bugun, gun=FOTMOB_PENCERE_GUN):
    """Son `gun` günün lig maçlarında FotMob'un 'sakat' (injury) yazdığı oyuncuların FotMob kimlikleri.

    Her ligin en yeni match_info / match_unavailable görüntüsü sezonun tamamını tutar; ek istek yok.
    """

    baslangic = bugun - timedelta(days=gun)
    kimlikler = set()

    for lig in LEAGUES:
        if not lig.fotmob_id:
            continue

        bilgi_yolu = latest_snapshot("fotmob", "match_info", lig.key)
        eksik_yolu = latest_snapshot("fotmob", "match_unavailable", lig.key)

        if bilgi_yolu is None or eksik_yolu is None:
            continue

        bilgi = pd.read_parquet(bilgi_yolu, columns=["match_id", "date"])
        eksik = pd.read_parquet(eksik_yolu)

        if eksik.empty or bilgi.empty:
            continue

        tarih = pd.to_datetime(bilgi["date"], errors="coerce").dt.date
        yakin = set(bilgi.loc[tarih >= baslangic, "match_id"])
        secili = eksik[(eksik["type"] == "injury") & eksik["match_id"].isin(yakin)]
        kimlikler |= {int(i) for i in secili["player_fotmob_id"].dropna()}

    return kimlikler


def fotmob_to_tm(fotmob_idleri, connect=get_connection):
    """FotMob kimlikleri → eşleşmiş Transfermarkt kimlikleri (core.players üzerinden)."""

    if not fotmob_idleri:
        return set()

    conn = connect()

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT tm_id FROM core.players WHERE fotmob_id = ANY(%s) AND tm_id IS NOT NULL;",
                        ([int(i) for i in fotmob_idleri],))
            return {int(r[0]) for r in cur.fetchall()}
    finally:
        conn.close()


def kontrolleri_oku(key):
    """Ligin son kontrol kaydı → {tm_id: checked_at (UTC)}; kayıt yoksa None."""

    yol = latest_snapshot("transfermarkt", "injury_checks", key)

    if yol is None:
        return None

    df = pd.read_parquet(yol)

    if df.empty:
        return {}

    zamanlar = pd.to_datetime(df["checked_at"], utc=True)

    return {int(i): z for i, z in zip(df["tm_id"], zamanlar)}


def ilk_kontroller(tm_idleri, cache_yolu, ust_sinir=None):
    """Kontrol kaydı henüz yokken: sakatlık sayfasının önbellek dosyası ne zaman yazıldıysa o tarih.

    `ust_sinir` (önceki lig dosyasının yazılma zamanı) verilirse daha yeni önbellek o tarihe çekilir: dosyadan
    sonra inen sayfa dosyada yoktur; böylece `onbellekte_yenilenenler` onu ağa gitmeden okutur.
    """

    kontroller = {}

    for tm_id in tm_idleri:
        yol = cache_yolu(tm_id)

        if yol.exists():
            zaman = pd.Timestamp(yol.stat().st_mtime, unit="s", tz="UTC")
            kontroller[int(tm_id)] = min(zaman, ust_sinir) if ust_sinir is not None else zaman

    return kontroller


def birlestir(onceki, yeni_satirlar, yenilenenler, kadro):
    """Ligin tam sakatlık kümesi: önceki görüntüden yenilenmeyen + hâlâ kadroda olanların satırları + taze satırlar."""

    if onceki is None or onceki.empty:
        return list(yeni_satirlar)

    kalan = onceki[onceki["player_tm_id"].isin(set(kadro)) & ~onceki["player_tm_id"].isin(set(yenilenenler))]

    return kalan.to_dict("records") + list(yeni_satirlar)


def onbellekte_yenilenenler(kontroller, cache_yolu):
    """Sakatlık sayfası son kontrolden sonra önbelleğe yeniden yazılmış oyuncular (günlük HAFIF güncellemesi)."""

    yenilenen = set()

    for tm_id, kontrol in kontroller.items():
        yol = cache_yolu(tm_id)

        if yol.exists() and pd.Timestamp(yol.stat().st_mtime, unit="s", tz="UTC") > kontrol:
            yenilenen.add(tm_id)

    return yenilenen
