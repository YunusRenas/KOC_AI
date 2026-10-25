import duckdb
import pytest

from ingest.kaggle_tm import csv_to_parquet
from migrate import migration_dosyalari


def test_csv_parquete_cevrilir_ve_satir_sayisi_doner(tmp_path):
    kaynak = tmp_path / "csv"
    kaynak.mkdir()
    (kaynak / "players.csv").write_text(
        "player_id,name,market_value_in_eur\n1,Ali,1000000\n2,Veli,\n", encoding="utf-8"
    )
    (kaynak / "clubs.csv").write_text("club_id,name\n10,Kulüp\n", encoding="utf-8")

    sayilar = csv_to_parquet(kaynak, tmp_path / "pq")

    assert sayilar == {"clubs": 1, "players": 2}
    satir = duckdb.sql(
        f"SELECT name, market_value_in_eur FROM '{(tmp_path / 'pq' / 'players.parquet').as_posix()}' ORDER BY player_id"
    ).fetchall()
    assert satir == [("Ali", 1000000), ("Veli", None)]
    assert not list((tmp_path / "pq").glob(".*.tmp"))


def test_migration_dosyalari_sirali_ve_numarali(tmp_path):
    for ad in ["002_b.sql", "001_a.sql", "notlar.txt"]:
        (tmp_path / ad).write_text("SELECT 1;", encoding="utf-8")

    assert [d.name for d in migration_dosyalari(tmp_path)] == ["001_a.sql", "002_b.sql"]


def test_ayni_numarali_migration_reddedilir(tmp_path):
    (tmp_path / "001_a.sql").write_text("", encoding="utf-8")
    (tmp_path / "001_b.sql").write_text("", encoding="utf-8")

    with pytest.raises(ValueError):
        migration_dosyalari(tmp_path)


@pytest.mark.db
def test_ingest_run_sayaclari_ve_durumu_kaydeder():
    from db import get_connection
    from ingest.runs import ingest_run

    with ingest_run("pytest", "deneme", "X") as run:
        run.ok(3)
        run.failed("bir hata")

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status, items_ok, items_failed, message, finished_at IS NOT NULL "
                "FROM core.ingest_runs WHERE id = %s;",
                (run.id,),
            )
            assert cur.fetchone() == ("partial", 3, 1, "bir hata", True)
            cur.execute("DELETE FROM core.ingest_runs WHERE source = 'pytest';")
        conn.commit()
    finally:
        conn.close()


@pytest.mark.db
def test_ingest_run_istisnada_failed_olarak_kapanir():
    from db import get_connection
    from ingest.runs import ingest_run

    with pytest.raises(RuntimeError):
        with ingest_run("pytest", "patlayan") as run:
            raise RuntimeError("boom")

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT status FROM core.ingest_runs WHERE id = %s;", (run.id,))
            assert cur.fetchone() == ("failed",)
            cur.execute("DELETE FROM core.ingest_runs WHERE source = 'pytest';")
        conn.commit()
    finally:
        conn.close()


def test_kaynakta_olmayan_oge_hata_sayilmaz():
    from ingest.runs import IngestRun

    run = IngestRun(run_id=0)
    run.ok()
    run.skipped("Teuta: FotMob kadro sunmuyor")
    run.skipped("Vora: FotMob kadro sunmuyor")

    assert (run.status, run.items_skipped, run.items_failed) == ("ok", 2, 0)


def test_hepsi_atlanan_calisma_ok_sayilir():
    from ingest.runs import IngestRun

    run = IngestRun(run_id=0)
    run.skipped("Kayserispor: FotMob kadro sunmuyor")

    assert run.status == "ok"


@pytest.mark.db
def test_ingest_run_atlananlari_kaydeder():
    from db import get_connection
    from ingest.runs import ingest_run

    with ingest_run("pytest", "atlanan", "X") as run:
        run.ok()
        run.skipped("Vora: FotMob kadro sunmuyor")

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT status, items_ok, items_skipped, message FROM core.ingest_runs WHERE id = %s;",
                        (run.id,))
            assert cur.fetchone() == ("ok", 1, 1, "atlandı: Vora: FotMob kadro sunmuyor")
            cur.execute("DELETE FROM core.ingest_runs WHERE source = 'pytest';")
        conn.commit()
    finally:
        conn.close()
