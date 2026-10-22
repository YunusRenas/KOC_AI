import pytest
from fastapi import HTTPException

from taktik.sinyaller import TakimVerisi


pytestmark = pytest.mark.db


def _kulup(client, ad):
    kulupler = client.get("/api/v2/clubs/search", params={"q": ad}).json()["clubs"]
    if not kulupler:
        pytest.skip("Kulüp verisi yok")
    return kulupler[0]["id"]


def test_yukle_gercek_takim(client):
    from taktik.veri import yukle

    kid = _kulup(client, "trabzon")
    t = yukle(kid, 5)
    assert isinstance(t, TakimVerisi) and t.kulup["id"] == kid
    assert len(t.maclar) <= 5
    if t.analiz:
        assert t.analiz["summary"]["matches"] <= 5
    oyuncu_idleri = {int(x) for x in t.oyuncular.player_id.dropna()} if not t.oyuncular.empty else set()
    assert set(t.istatistik) <= oyuncu_idleri
    assert all(isinstance(v, (int, float)) for v in t.lig_baski)


def test_bilinmeyen_kulup_404():
    from taktik.veri import yukle

    with pytest.raises(HTTPException) as hata:
        yukle(999999999)
    assert hata.value.status_code == 404


def test_get_opponent_cevabi_degismedi(client):
    kid = _kulup(client, "trabzon")
    veri = client.get(f"/api/v2/opponent/{kid}", params={"last": 5}).json()
    assert set(veri) == {"ok", "club", "unavailable", "analysis"}
    assert veri["club"]["id"] == kid and "strength" in veri["club"]
