import pytest

from ingest.dogrula import lig_kapsami


pytestmark = pytest.mark.db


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
