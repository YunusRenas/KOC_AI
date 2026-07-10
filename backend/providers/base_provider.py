from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class ProviderResult:
    ok: bool
    provider_name: str
    operation: str
    data: list = field(default_factory=list)
    raw_response: dict = field(default_factory=dict)
    error: str = None

    def to_dict(self):
        return {
            "ok": self.ok,
            "provider_name": self.provider_name,
            "operation": self.operation,
            "data": self.data,
            "raw_response": self.raw_response,
            "error": self.error
        }


class BaseFootballProvider(ABC):
    """
    Tüm futbol veri sağlayıcıları için ortak soyut sınıf.

    Sportmonks, API-Football, football-data.org veya CSV provider
    bu sınıfın metodlarını kendi yapısına göre uygulayacak.
    """

    provider_name = "BASE_PROVIDER"

    @abstractmethod
    def status(self):
        pass

    @abstractmethod
    def get_leagues(self, country=None, season=None):
        pass

    @abstractmethod
    def get_teams(self, league_id=None, season=None, search=None):
        pass

    @abstractmethod
    def get_team_squad(self, team_id=None, season=None):
        pass

    @abstractmethod
    def get_player_statistics(self, player_id=None, team_id=None, league_id=None, season=None):
        pass