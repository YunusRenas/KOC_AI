import json
import http.client
import urllib.parse

from external_api_config import ExternalApiConfig


class ApiFootballClient:
    """
    API-Football bağlantı client'ı.

    Bu client sadece dış API'ye istek atar.
    Veritabanına kayıt işlemi sync servislerinde yapılır.
    """

    def __init__(self):
        self.provider_name = ExternalApiConfig.PROVIDER_NAME
        self.base_url = ExternalApiConfig.BASE_URL.rstrip("/")
        self.timeout_seconds = ExternalApiConfig.TIMEOUT_SECONDS

        parsed_url = urllib.parse.urlparse(self.base_url)

        self.scheme = parsed_url.scheme
        self.host = parsed_url.netloc

        if not self.host:
            raise RuntimeError("API base URL hatalı. backend/.env içindeki API_FOOTBALL_BASE_URL değerini kontrol et.")

    def _build_path(self, endpoint, params=None):
        if params is None:
            params = {}

        clean_endpoint = "/" + endpoint.strip("/")

        query_params = {}

        for key, value in params.items():
            if value is not None and value != "":
                query_params[key] = value

        query_string = urllib.parse.urlencode(query_params)

        if query_string:
            return f"{clean_endpoint}?{query_string}"

        return clean_endpoint

    def get(self, endpoint, params=None):
        """
        Genel GET isteği.

        Örnek:
        client.get("/leagues", {"country": "England", "season": "2025"})
        """

        if not ExternalApiConfig.has_api_key():
            raise RuntimeError(
                "API key bulunamadı. backend/.env dosyasında API_FOOTBALL_KEY değerini doldur."
            )

        path = self._build_path(endpoint, params)

        headers = {
            "x-apisports-key": ExternalApiConfig.API_KEY
        }

        try:
            if self.scheme != "https":
                raise RuntimeError("API base URL https olmalı.")

            connection = http.client.HTTPSConnection(
                self.host,
                timeout=self.timeout_seconds
            )

            connection.request(
                method="GET",
                url=path,
                headers=headers
            )

            response = connection.getresponse()
            response_text = response.read().decode("utf-8", errors="ignore")

            try:
                data = json.loads(response_text)
            except Exception:
                raise RuntimeError(
                    f"API JSON cevabı çözülemedi. HTTP: {response.status} | Cevap: {response_text}"
                )

            return data

        except Exception as error:
            raise RuntimeError(
                f"API client hatası: {error}"
            )

        finally:
            try:
                connection.close()
            except Exception:
                pass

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