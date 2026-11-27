import threading
import time
from collections import defaultdict, deque


class GirisSiniri:
    """Bellek içi giriş denemesi sınırı. Anahtar: "<ad küçük harf>|<ip>"."""

    def __init__(self, limit: int = 10, pencere_sn: int = 900, saat=time.monotonic):
        self.limit = limit
        self.pencere_sn = pencere_sn
        self._saat = saat
        self._hatalar: dict[str, deque] = defaultdict(deque)
        self._kilit = threading.Lock()   # sync uçlar iş parçacığı havuzunda koşar

    def _eskileri_at(self, anahtar: str) -> deque:
        kuyruk = self._hatalar[anahtar]
        sinir = self._saat() - self.pencere_sn
        while kuyruk and kuyruk[0] <= sinir:
            kuyruk.popleft()
        if not kuyruk:
            self._hatalar.pop(anahtar, None)
        return kuyruk

    def engelli_mi(self, anahtar: str) -> bool:
        with self._kilit:
            return len(self._eskileri_at(anahtar)) >= self.limit

    def hatali(self, anahtar: str) -> None:
        with self._kilit:
            self._eskileri_at(anahtar)
            self._hatalar[anahtar].append(self._saat())

    def temizle(self, anahtar: str) -> None:
        with self._kilit:
            self._hatalar.pop(anahtar, None)
