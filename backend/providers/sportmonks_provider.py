import json
import http.client
import urllib.parse

from data_provider_config import DataProviderConfig
from providers.base_provider import BaseFootballProvider, ProviderResult


class SportmonksFootballProvider(BaseFootballProvider):
    """
    Sportmonks Football API provider client.

    Bu dosya sadece Sportmonks API'ye istek atar.
    Veritabanına kayıt işlemleri sonraki sync servislerinde yapılacak.
    """

    provider_name = "SPORTMONKS"

    def __init__(self):
        self.base_url = DataProviderConfig.SPORTMONKS_BASE_URL.rstrip("/")
        self.api_token = DataProviderConfig.SPORTMONKS_API_TOKEN

        parsed_url = urllib.parse.urlparse(self.base_url)

        self.scheme = parsed_url.scheme
        self.host = parsed_url.netloc
        self.base_path = parsed_url.path.rstrip("/")

        if not self.host:
            raise RuntimeError("SPORTMONKS_BASE_URL hatalı. backend/.env dosyasını kontrol et.")

    def is_configured(self):
        if not self.api_token:
            return False

        if "..." in self.api_token:
            return False

        if len(self.api_token) < 10:
            return False

        return True

    def _build_path(self, endpoint, params=None):
        if params is None:
            params = {}

        clean_endpoint = "/" + endpoint.strip("/")

        query_params = {}

        for key, value in params.items():
            if value is not None and value != "":
                query_params[key] = value

        query_params["api_token"] = self.api_token

        query_string = urllib.parse.urlencode(query_params)

        return f"{self.base_path}{clean_endpoint}?{query_string}"

    def get_raw(self, endpoint, params=None):
        if not self.is_configured():
            return {
                "ok": False,
                "error": "Sportmonks token yok. backend/.env içinde SPORTMONKS_API_TOKEN değerini doldur.",
                "data": [],
                "raw_response": {}
            }

        if self.scheme != "https":
            return {
                "ok": False,
                "error": "Sportmonks base URL https olmalı.",
                "data": [],
                "raw_response": {}
            }

        path = self._build_path(endpoint, params)

        connection = None

        try:
            connection = http.client.HTTPSConnection(
                self.host,
                timeout=30
            )

            connection.request(
                method="GET",
                url=path,
                headers={}
            )

            response = connection.getresponse()
            response_text = response.read().decode("utf-8", errors="ignore")

            try:
                response_json = json.loads(response_text)
            except Exception:
                return {
                    "ok": False,
                    "error": f"JSON cevap çözülemedi. HTTP {response.status}. Cevap: {response_text[:500]}",
                    "data": [],
                    "raw_response": {
                        "http_status": response.status,
                        "response_text": response_text[:1000]
                    }
                }

            if response.status >= 400:
                return {
                    "ok": False,
                    "error": f"HTTP hata: {response.status}",
                    "data": [],
                    "raw_response": response_json
                }

            data = response_json.get("data", [])

            if isinstance(data, dict):
                data = [data]

            if not isinstance(data, list):
                data = []

            return {
                "ok": True,
                "error": None,
                "data": data,
                "raw_response": response_json
            }

        except Exception as error:
            return {
                "ok": False,
                "error": str(error),
                "data": [],
                "raw_response": {}
            }

        finally:
            if connection:
                connection.close()

    def status(self):
        """
        Sportmonks'ta ayrı bir status endpoint kullanmak yerine
        token ve bağlantıyı küçük bir leagues isteğiyle test ediyoruz.
        """
        raw = self.get_raw(
            "/leagues",
            {
                "per_page": 1
            }
        )

        return ProviderResult(
            ok=raw["ok"],
            provider_name=self.provider_name,
            operation="status",
            data=raw["data"],
            raw_response=raw["raw_response"],
            error=raw["error"]
        )

    def get_leagues(self, country=None, season=None):
        params = {
            "per_page": 10
        }

        raw = self.get_raw("/leagues", params)

        return ProviderResult(
            ok=raw["ok"],
            provider_name=self.provider_name,
            operation="get_leagues",
            data=raw["data"],
            raw_response=raw["raw_response"],
            error=raw["error"]
        )

    def get_teams(self, league_id=None, season=None, search=None):
        params = {
            "per_page": 10
        }

        raw = self.get_raw("/teams", params)

        return ProviderResult(
            ok=raw["ok"],
            provider_name=self.provider_name,
            operation="get_teams",
            data=raw["data"],
            raw_response=raw["raw_response"],
            error=raw["error"]
        )

    def get_team_squad(self, team_id=None, season=None):
        if not team_id:
            return ProviderResult(
                ok=False,
                provider_name=self.provider_name,
                operation="get_team_squad",
                data=[],
                raw_response={},
                error="team_id verilmedi."
            )

        raw = self.get_raw(
            f"/teams/{team_id}",
            {
                "include": "players"
            }
        )

        return ProviderResult(
            ok=raw["ok"],
            provider_name=self.provider_name,
            operation="get_team_squad",
            data=raw["data"],
            raw_response=raw["raw_response"],
            error=raw["error"]
        )

    def get_player_statistics(self, player_id=None, team_id=None, league_id=None, season=None):
        if player_id:
            endpoint = f"/players/{player_id}"
        else:
            endpoint = "/players"

        params = {
            "per_page": 10
        }

        raw = self.get_raw(endpoint, params)

        return ProviderResult(
            ok=raw["ok"],
            provider_name=self.provider_name,
            operation="get_player_statistics",
            data=raw["data"],
            raw_response=raw["raw_response"],
            error=raw["error"]
        )