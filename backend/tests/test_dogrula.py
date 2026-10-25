import pytest

from ingest.dogrula import kaynakta_olmayanlar_satiri, lig_degerlendir, lig_kapsami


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
