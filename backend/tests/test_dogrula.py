from datetime import date

import pytest

from ingest import dogrula

from ingest.dogrula import (
    istatistik_degerlendir, kaynakta_olmayanlar_satiri, lig_degerlendir, lig_kapsami,
    mac_istatistik_kapsami, profil_12m_degerlendir, profil_12m_kapsami,
)


def kapsam(**degerler):
    k = {"kulup": 20, "aktif": 600, "fm": 500, "eslesen": 450, "fm_genc": 0, "fm_genc_aktif": 0,
         "sakatlik": 0, "istatistik": 0}
    return {**k, **degerler}


def test_sadece_fotmobdaki_gencler_kulup_basi_ve_eslesmeye_sayilmaz():
    # BRA1: FotMob 20 yaş altını A kadroda gösterir, Transfermarkt göstermez → karşılıkları yok
    sonuc = lig_degerlendir("BRA1", kapsam(aktif=932, fm=890, eslesen=632, fm_genc=254, fm_genc_aktif=254),
                            tm_var=True)

    assert sonuc["kulup_basi"] == pytest.approx((932 - 254) / 20)
    assert sonuc["oran"] == pytest.approx(632 / (890 - 254))
    assert sonuc["uyarilar"] == []


def test_gercek_dusuk_eslesme_yine_uyarir():
    sonuc = lig_degerlendir("COL1", kapsam(fm=500, eslesen=300, fm_genc=50), tm_var=True)

    assert sonuc["uyarilar"] == ["COL1: eşleşme oranı 67%"]


def test_fotmob_verisi_olmayan_ligde_oran_yok():
    sonuc = lig_degerlendir("TUR2", kapsam(fm=0, eslesen=0), tm_var=True)

    assert sonuc["oran"] is None
    assert sonuc["uyarilar"] == []


def test_kaynakta_olmayanlar_bilgi_satiri():
    assert kaynakta_olmayanlar_satiri(("fotmob", "squads", "ALB1", 1, 9)) ==         "fotmob/squads/ALB1: 9 öğe kaynakta yok (1 ok)"


@pytest.mark.db
def test_lig_kapsami_oyuncuyu_sakatlik_sayisi_kadar_saymaz():
    """Sakatlık ve istatistik tablolarıyla birleşme oyuncu sayılarını katlamamalı."""
    from db import get_connection

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT cl.competition_key, count(*) FILTER (WHERE p.is_active),
                       count(*) FILTER (WHERE p.fotmob_id IS NOT NULL),
                       count(*) FILTER (WHERE p.tm_id IS NOT NULL AND p.fotmob_id IS NOT NULL)
                FROM core.players p JOIN core.clubs cl ON cl.id = p.current_club_id
                GROUP BY 1;
                """
            )
            beklenen = {k: (a, f, e) for k, a, f, e in cur.fetchall()}
            rapor = lig_kapsami(cur)
    finally:
        conn.close()

    assert beklenen, "veritabanında kulüplü oyuncu yok"
    for lig, (aktif, fm, eslesen) in beklenen.items():
        assert (rapor[lig]["aktif"], rapor[lig]["fm"], rapor[lig]["eslesen"]) == (aktif, fm, eslesen), lig


def mac_kapsami(**degerler):
    return {**{"mac": 300, "istatistik_mac": 290, "isi_mac": 280, "eslesme": 0.95}, **degerler}


def test_maç_istatistigi_kaynakta_yoksa_bilgi_verir():
    assert istatistik_degerlendir("BUL1", mac_kapsami(istatistik_mac=0, isi_mac=0, eslesme=None)) == [
        ("info", "BUL1: maç başı istatistik kaynakta yok")]


def test_dusuk_istatistik_eslesmesi_uyarir():
    assert istatistik_degerlendir("COL1", mac_kapsami(eslesme=0.62)) == [
        ("warn", "COL1: maç istatistiği oyuncu eşleşmesi %62")]


def test_iyi_istatistik_kapsami_sessiz_kalir():
    assert istatistik_degerlendir("TUR1", mac_kapsami()) == []


def test_macsiz_ligde_istatistik_uyarisi_yok():
    assert istatistik_degerlendir("TUR2", mac_kapsami(mac=0, istatistik_mac=0, isi_mac=0, eslesme=None)) == []


@pytest.mark.db
def test_mac_istatistik_kapsami_lig_basina_sayilari_verir():
    from db import get_connection

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            rapor = mac_istatistik_kapsami(cur)
    finally:
        conn.close()

    assert rapor
    for k in rapor.values():
        assert set(k) == {"mac", "istatistik_mac", "isi_mac", "eslesme"}


def k12(**degerler):
    k = {"satir": 9000, "window_end": date(2026, 11, 1), "son_mac": date(2026, 11, 1),
         "yuzdelik_disi": 0, "lig_esik": {}}
    return {**k, **degerler}


def test_profil_12m_bos_tablo_kaldi():
    assert profil_12m_degerlendir(k12(satir=0, window_end=None))[0][0] == "fail"


def test_profil_12m_eski_pencere_kaldi():
    sonuc = profil_12m_degerlendir(k12(window_end=date(2026, 10, 25)))
    fail = [m for d, m in sonuc if d == "fail"]
    assert fail and "2026-10-25" in fail[0] and "2026-11-01" in fail[0]


def test_profil_12m_yuzdelik_disi_kaldi():
    assert any(d == "fail" for d, _ in profil_12m_degerlendir(k12(yuzdelik_disi=3)))


def test_profil_12m_saglam_bilgi_satirlari():
    sonuc = profil_12m_degerlendir(k12(lig_esik={"ENG1": 310, "TUR2": 250}))
    assert not any(d == "fail" for d, _ in sonuc)
    assert ("info", "ENG1: 450+ dk oyuncu 310") in sonuc
    assert ("info", "TUR2: 450+ dk oyuncu 250") in sonuc


class SahteImlec:
    def execute(self, sorgu, *a):
        pass

    def fetchone(self):
        return (5, date(2026, 11, 1), 0)

    def fetchall(self):
        return []


def test_profil_12m_son_mac_profil_hesabindaki_pencereden_gelir(monkeypatch):
    # player_id'si boş maçlar pencere sonunu etkilemez: tanım tek yerde (profile_12m.pencere)
    monkeypatch.setattr(dogrula, "pencere", lambda cur: (date(2025, 11, 1), date(2026, 11, 1)))
    assert profil_12m_kapsami(SahteImlec())["son_mac"] == date(2026, 11, 1)

    monkeypatch.setattr(dogrula, "pencere", lambda cur: None)
    assert profil_12m_kapsami(SahteImlec())["son_mac"] is None


def test_kosu_kapsami_bilgi_satiri():
    from ingest.dogrula import kosu_kapsami_degerlendir
    assert kosu_kapsami_degerlendir([("ENG1", 421, 460)]) == [("info", "koşu verisi: ENG1 421/460 maç")]
    assert kosu_kapsami_degerlendir([]) == []


@pytest.mark.db
def test_kosu_kapsami_yalniz_verili_ligler():
    from db import get_connection
    from ingest.dogrula import kosu_kapsami

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            for mac, lig, mesafe in ((987658001, "PYT1", 10000.0), (987658002, "PYT1", None), (987658003, "PYT2", None)):
                cur.execute("INSERT INTO core.match_player_stats (source, match_id, player_ref, competition_ref, distance) "
                            "VALUES ('fotmob', %s, 'fm:1', %s, %s);", (mac, lig, mesafe))
            sonuc = {lig: (v, t) for lig, v, t in kosu_kapsami(cur)}
    finally:
        conn.rollback()
        conn.close()

    assert sonuc["PYT1"] == (1, 2) and "PYT2" not in sonuc
