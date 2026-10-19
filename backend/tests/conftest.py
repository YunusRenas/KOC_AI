import pytest


def _veritabani_var_mi():
    try:
        from db import get_connection

        conn = get_connection()
        conn.close()
        return True
    except Exception:
        return False


VERITABANI_VAR = _veritabani_var_mi()


def pytest_collection_modifyitems(config, items):
    if VERITABANI_VAR:
        return

    atla = pytest.mark.skip(reason="Veritabanı bağlantısı yok")

    for item in items:
        if "db" in item.keywords:
            item.add_marker(atla)


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    import api

    return TestClient(api.app)
