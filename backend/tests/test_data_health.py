import pytest


@pytest.mark.db
def test_veri_sagligi_ucu(client):
    cevap = client.get("/api/v2/data/health")

    assert cevap.status_code == 200

    veri = cevap.json()
    assert veri["ok"] is True
    assert {"runs_tracked", "stale", "failed_last_run", "leagues_total"} <= veri["summary"].keys()
    assert veri["summary"]["leagues_total"] >= 30

    for kaynak in veri["sources"]:
        assert {"source", "job", "status", "stale", "age_days"} <= kaynak.keys()
