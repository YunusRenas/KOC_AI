"""Transfermarkt sayfalarından veri çıkaran saf fonksiyonlar (ağ erişimi yok).

Her fonksiyon HTML metni alır, sözlük listesi döndürür. Sayfa yapısı değişirse
testler (tests/test_tm_parsers.py) kayıtlı örnek sayfalarla bunu yakalar.
"""

import re
from datetime import date, datetime

from bs4 import BeautifulSoup


_VEREIN_RE = re.compile(r"/([^/]+)/(?:startseite|kader)/verein/(\d+)")
_SPIELER_RE = re.compile(r"/([^/]+)/profil/spieler/(\d+)")
_PAGE_RE = re.compile(r"/page/(\d+)")


# ---------------- küçük dönüştürücüler ----------------

def _metin(etiket):
    return etiket.get_text(" ", strip=True) if etiket else ""


def parse_tarih(metin):
    """'16/12/2003', '16/12/2003 (22)' veya 'Dec 16, 2003' → date; boş/'-' → None."""

    metin = (metin or "").strip()
    eslesme = re.search(r"(\d{2})/(\d{2})/(\d{4})", metin)

    if eslesme:
        gun, ay, yil = map(int, eslesme.groups())
        return date(yil, ay, gun)

    eslesme = re.search(r"([A-Z][a-z]{2}) (\d{1,2}), (\d{4})", metin)

    if eslesme:
        return datetime.strptime(" ".join(eslesme.groups()), "%b %d %Y").date()

    return None


def parse_piyasa_degeri(metin):
    """'€1.62m' → 1620000, '€500k' → 500000, '€1.2bn' → 1200000000, '-' → None.

    Birim bazı sayfalarda büyük harfle gelir ('€8.0M'); büyük/küçük harf ayırt edilmez.
    """

    eslesme = re.search(r"€\s*([\d.,]+)\s*(bn|m|k|th\.)?", metin or "", re.IGNORECASE)

    if not eslesme:
        return None

    sayi = float(eslesme.group(1).replace(",", "."))
    carpan = {"bn": 1e9, "m": 1e6, "k": 1e3, "th.": 1e3}.get((eslesme.group(2) or "").lower(), 1)

    return int(round(sayi * carpan))


def parse_boy(metin):
    """'1,88m' → 188; '-' → None."""

    eslesme = re.search(r"(\d)[,.](\d{2})\s*m", metin or "")

    return int(eslesme.group(1) + eslesme.group(2)) if eslesme else None


def parse_tamsayi(metin):
    eslesme = re.search(r"\d+", metin or "")

    return int(eslesme.group(0)) if eslesme else None


# ---------------- sayfa ayrıştırıcıları ----------------

def parse_competition_clubs(html):
    """Lig ana sayfası → [{tm_id, slug, name}]."""

    soup = BeautifulSoup(html, "lxml")
    tablo = soup.select_one("table.items")
    kulupler = {}

    if tablo is None:
        return []

    for satir in tablo.select("tbody > tr"):
        link = satir.select_one("td.hauptlink a[href*='/verein/']")

        if link is None:
            continue

        eslesme = _VEREIN_RE.search(link["href"])

        if eslesme:
            tm_id = int(eslesme.group(2))
            kulupler[tm_id] = {
                "tm_id": tm_id,
                "slug": eslesme.group(1),
                "name": link.get("title") or _metin(link),
            }

    return list(kulupler.values())


def parse_squad(html):
    """Detaylı kadro sayfası (/kader/verein/{id}/saison_id/{yil}/plus/1) → oyuncu listesi."""

    soup = BeautifulSoup(html, "lxml")
    tablo = soup.select_one("table.items")

    if tablo is None:
        return []

    basliklar = [_metin(th).lower() for th in tablo.select("thead th")]

    def sutun(ad):
        for i, baslik in enumerate(basliklar):
            if baslik.startswith(ad):
                return i
        return None

    i_dogum = sutun("date of birth")
    i_uyruk = sutun("nat")
    i_boy = sutun("height")
    i_ayak = sutun("foot")
    i_katilim = sutun("joined")
    i_sozlesme = sutun("contract")
    i_deger = sutun("market value")

    oyuncular = []

    for satir in tablo.select("tbody > tr"):
        hucreler = satir.find_all("td", recursive=False)
        link = satir.select_one("td.hauptlink a[href*='/profil/spieler/']")

        if link is None or len(hucreler) < len(basliklar):
            continue

        eslesme = _SPIELER_RE.search(link["href"])
        ic_tablo = satir.select_one("table.inline-table")
        pozisyon = _metin(ic_tablo.select("tr")[-1]) if ic_tablo else None

        def hucre(i):
            return hucreler[i] if i is not None and i < len(hucreler) else None

        uyruklar = [img.get("title") for img in (hucre(i_uyruk) or satir).select("img.flaggenrahmen")]

        oyuncular.append({
            "tm_id": int(eslesme.group(2)),
            "slug": eslesme.group(1),
            "name": _metin(link),
            "sub_position": pozisyon or None,
            "date_of_birth": parse_tarih(_metin(hucre(i_dogum))),
            "nationality": uyruklar[0] if uyruklar else None,
            "height_cm": parse_boy(_metin(hucre(i_boy))),
            "foot": (_metin(hucre(i_ayak)) or None) if i_ayak is not None else None,
            "joined": parse_tarih(_metin(hucre(i_katilim))),
            "contract_until": parse_tarih(_metin(hucre(i_sozlesme))),
            "market_value_eur": parse_piyasa_degeri(_metin(hucre(i_deger))),
        })

    return oyuncular


def parse_injuries(html):
    """Sakatlık geçmişi sayfası → [{season, injury_raw, date_from, date_until, days_out, games_missed}]."""

    soup = BeautifulSoup(html, "lxml")
    tablo = soup.select_one("table.items")

    if tablo is None:
        return []

    kayitlar = []

    for satir in tablo.select("tbody > tr"):
        h = satir.find_all("td", recursive=False)

        if len(h) < 6:
            continue

        kayitlar.append({
            "season": _metin(h[0]) or None,
            "injury_raw": _metin(h[1]),
            "date_from": parse_tarih(_metin(h[2])),
            "date_until": parse_tarih(_metin(h[3])),
            "days_out": parse_tamsayi(_metin(h[4])),
            "games_missed": parse_tamsayi(_metin(h[5])),
        })

    return kayitlar


def injury_page_count(html):
    """Sayfalama varsa toplam sayfa sayısı, yoksa 1."""

    sayfalar = [int(n) for n in _PAGE_RE.findall(html)]

    return max(sayfalar, default=1)


def parse_injured_returns(html):
    """Lig 'sakat oyuncular' sayfası (/verletztespieler/wettbewerb/{kod}) → {tm_id: tahmini dönüş tarihi ya da None}.

    Sayfa sırası korunur.
    """

    soup = BeautifulSoup(html, "lxml")
    tablo = soup.select_one("table.items")

    if tablo is None:
        return {}

    basliklar = [_metin(th).lower() for th in tablo.select("thead th")]
    i_donus = basliklar.index("until") if "until" in basliklar else None
    donusler = {}

    for satir in tablo.select(":scope > tbody > tr"):
        link = satir.select_one("td.hauptlink a[href*='/profil/spieler/']")
        eslesme = _SPIELER_RE.search(link["href"]) if link else None

        if eslesme is None:
            continue

        hucreler = satir.find_all("td", recursive=False)
        donus = None

        if i_donus is not None and i_donus < len(hucreler):
            donus = parse_tarih(_metin(hucreler[i_donus]))

        donusler.setdefault(int(eslesme.group(2)), donus)

    return donusler


def parse_injured_list(html):
    """Lig 'sakat oyuncular' sayfası → benzersiz tm_id listesi (sayfa sırasıyla)."""

    return list(parse_injured_returns(html))
