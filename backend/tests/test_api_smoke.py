import pytest


def test_cors_sadece_izinli_adrese_acik(client):
    istek = {"Access-Control-Request-Method": "GET"}

    izinli = client.options(
        "/api/v1/health", headers={**istek, "Origin": "http://localhost:5173"}
    )
    yabanci = client.options(
        "/api/v1/health", headers={**istek, "Origin": "http://kotu-site.com"}
    )

    assert izinli.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert yabanci.headers.get("access-control-allow-origin") is None


def test_ana_sayfa_calisir(client):
    assert client.get("/").status_code == 200


@pytest.mark.db
@pytest.mark.parametrize(
    "adres",
    [
        "/api/v1/health",
        "/api/v1/info",
        "/api/v1/dashboard/summary",
        "/api/v1/coach/examples",
    ],
)
def test_temel_uclar_200_doner(client, adres):
    cevap = client.get(adres)

    assert cevap.status_code == 200
    assert cevap.json().get("ok", True) is True
