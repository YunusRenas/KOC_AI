import json
import urllib.parse
import urllib.request
import urllib.error

from external_api_config import ExternalApiConfig


class ApiFootballClient:
    """
    API-Football bağlantı client'ı.
    Bu dosya sadece dış API'ye istek atar.
    Veritabanına kayıt işlemini daha sonraki sync servislerinde yapacağız.
    """

    def __init__(self):
        self.provider_name = ExternalApiConfig.PROVIDER_NAME
        self.base_url = ExternalApiConfig.BASE_URL.rstrip("/")
        self.timeout_seconds = ExternalApiConfig.TIMEOUT_SECONDS

    def _build_url(self, endpoint, params=None):
        if params is None:
            params = {}

        clean_endpoint = endpoint.strip("/")

        query_params = {}

        for key, value in params.items():
            if value is not None and value != "":
                query_params[key] = value

        query_string = urllib.parse.urlencode(query_params)

        url = f"{self.base_url}/{clean_endpoint}"

        if query_string:
            url = f"{url}?{query_string}"

        return url

    def get(self, endpoint, params=None):
        """
        Genel GET isteği.
        Örnek:
        client.get("/leagues", {"country": "England", "season": "2024"})
        """

        if not ExternalApiConfig.has_api_key():
            raise RuntimeError(
                "API key bulunamadı. backend/.env dosyasında API_FOOTBALL_KEY değerini doldur."
            )

        url = self._build_url(endpoint, params)

        headers = ExternalApiConfig.headers()
        headers["Accept"] = "application/json"

        request = urllib.request.Request(
            url=url,
            headers=headers,
            method="GET"
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                response_text = response.read().decode("utf-8")
                return json.loads(response_text)

        except urllib.error.HTTPError as error:
            error_body = error.read().decode("utf-8", errors="ignore")

            raise RuntimeError(
                f"API HTTP hatası: {error.code} | {error.reason} | {error_body}"
            )

        except urllib.error.URLError as error:
            raise RuntimeError(
                f"API bağlantı hatası: {error.reason}"
            )

        except Exception as error:
            raise RuntimeError(
                f"Beklenmeyen API client hatası: {error}"
            )

    def status(self):
        return self.get("/status")

    def leagues(self, country=None, season=None):
        return self.get(
            "/leagues",
            {
                "country": country,
                "season": season
            }
        )

    def teams(self, league_id=None, season=None, country=None, search=None):
        return self.get(
            "/teams",
            {
                "league": league_id,
                "season": season,
                "country": country,
                "search": search
            }
        )

    def players(self, league_id=None, season=None, team_id=None, search=None, page=1):
        return self.get(
            "/players",
            {
                "league": league_id,
                "season": season,
                "team": team_id,
                "search": search,
                "page": page
            }
        )

    def player_squads(self, team_id):
        return self.get(
            "/players/squads",
            {
                "team": team_id
            }
        )