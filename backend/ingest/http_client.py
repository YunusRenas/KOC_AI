import hashlib
import logging
import random
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

from ingest.paths import CACHE_DIR


# ============================================================
# NAZİK HTTP İSTEMCİSİ
# ============================================================
# - Aynı siteye istekler arasında en az `min_delay` saniye bekler.
# - Geçici hatalarda (zaman aşımı, 429, 5xx) artan bekleme ile tekrar dener.
# - Başarılı cevapları diske yazar; `max_age` süresi dolmadan aynı sayfa
#   tekrar istenirse siteye gitmeden önbellekten döner.


logger = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/141.0 Safari/537.36"
)

TEKRAR_DENENECEK_KODLAR = {429, 500, 502, 503, 504}


class FetchError(Exception):
    def __init__(self, url, message, status_code=None):
        super().__init__(f"{url}: {message}")
        self.url = url
        self.status_code = status_code


class PoliteHttpClient:
    def __init__(
        self,
        min_delay=3.0,
        max_retries=4,
        timeout=30,
        cache_dir=CACHE_DIR,
        session=None,
        sleep=time.sleep,
        clock=time.monotonic,
    ):
        self.min_delay = min_delay
        self.max_retries = max_retries
        self.timeout = timeout
        self.cache_dir = Path(cache_dir)
        self.session = session or requests.Session()
        self.session.headers.update(
            {"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"}
        )
        self._sleep = sleep
        self._clock = clock
        self._son_istek = {}
        self._kilit = threading.Lock()

    # ---------------- önbellek ----------------

    def _cache_path(self, url):
        host = urlparse(url).netloc.replace(":", "_")
        anahtar = hashlib.sha256(url.encode("utf-8")).hexdigest()
        return self.cache_dir / host / anahtar[:2] / f"{anahtar}.html"

    def _cache_oku(self, url, max_age):
        if max_age is None:
            return None

        yol = self._cache_path(url)

        if not yol.exists():
            return None

        if time.time() - yol.stat().st_mtime > max_age:
            return None

        return yol.read_text(encoding="utf-8")

    def _cache_yaz(self, url, metin):
        yol = self._cache_path(url)
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(metin, encoding="utf-8")

    # ---------------- hız sınırı ----------------

    def _sirayi_bekle(self, host):
        with self._kilit:
            son = self._son_istek.get(host)

            if son is not None:
                gecen = self._clock() - son
                kalan = self.min_delay - gecen

                if kalan > 0:
                    self._sleep(kalan)

            self._son_istek[host] = self._clock()

    # ---------------- ana metot ----------------

    def get_text(self, url, max_age=None):
        """Sayfayı metin olarak döndürür.

        max_age: saniye. Önbellekteki kopya bundan yeniyse siteye gidilmez.
        None verilirse önbellek okunmaz (ama başarılı cevap yine yazılır).
        """

        onbellek = self._cache_oku(url, max_age)

        if onbellek is not None:
            return onbellek

        host = urlparse(url).netloc
        son_hata = None

        for deneme in range(self.max_retries + 1):
            self._sirayi_bekle(host)

            try:
                cevap = self.session.get(url, timeout=self.timeout)
            except (
                requests.Timeout,
                requests.ConnectionError,
                requests.exceptions.ChunkedEncodingError,  # cevap yarıda kesildi
            ) as hata:
                son_hata = FetchError(url, f"bağlantı hatası: {hata}")
            else:
                if cevap.status_code == 200:
                    self._cache_yaz(url, cevap.text)
                    return cevap.text

                if cevap.status_code not in TEKRAR_DENENECEK_KODLAR:
                    raise FetchError(url, f"HTTP {cevap.status_code}", cevap.status_code)

                son_hata = FetchError(url, f"HTTP {cevap.status_code}", cevap.status_code)

            if deneme < self.max_retries:
                bekleme = self.min_delay * (2 ** deneme) + random.uniform(0, 1)
                logger.warning("%s — %.0f sn sonra tekrar denenecek", son_hata, bekleme)
                self._sleep(bekleme)

        raise son_hata
