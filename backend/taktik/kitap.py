"""Kural kitabını (YAML) okur ve doğrular.

    taktik/kurallar/<kategori>.yaml   kurallar (kategori = dosya adı)
    taktik/kartlar.yaml               genel taktik bilgi kartları

Hatalı kural ya da okunamayan dosya atlanır ve `hatalar` listesine yazılır; motor diğerleriyle çalışır.
Dosyalar değişince (değişiklik zamanı) kitap kendini yeniden okur: API'yi yeniden başlatmak gerekmez.
"""

import threading
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from taktik.kosul import KosulHatasi, derle
from taktik.sablon import SablonHatasi, alanlar
from taktik.sinyaller import BILINEN_SINYALLER


VARSAYILAN = Path(__file__).parent
DILLER = ("tr", "en")
TARAFLAR = {"rakip", "iki_taraf"}
DURUMLAR = {"taslak", "onayli"}
ONCELIKLER = {1, 2, 3}
DIZILIS_DOSYASI = "dizilis.yaml"
# Kural dosyası adı = başlık (kategori); arayüzdeki sekmeler de bu listeden (frontend/src/lib/tactics.js)
KATEGORILER = ("eslesmeler", "savunma", "hucum", "oyun_yapisi", "duran_top", "baski", "son_dakikalar", "eksikler", "dizilis")


@dataclass
class Kural:
    id: str
    kategori: str
    baslik: dict
    taraf: str
    durum: str
    yazar: str
    oncelik: int
    kosul: object
    oneri: dict
    neden: dict
    dizilis_etkisi: dict
    dosya: str
    bastirir: tuple = ()          # ikisi birden tetiklenince gizlenen kural id'leri (aynı öneri, zayıf kanıt)
    yon: str | None = None        # savunma / hucum: "kornerini nasıl engelleriz" sorusuna hücum önerisi gitmesin


@dataclass
class Kart:
    id: str
    dizilis: list
    konu: str
    anahtar: dict
    metin: dict
    durum: str
    yazar: str


@dataclass
class Kitap:
    kurallar: list = field(default_factory=list)
    kartlar: list = field(default_factory=list)
    hatalar: list = field(default_factory=list)


class _Hata(ValueError):
    pass


def _iki_dilli(ham, alan, liste=False):
    """liste=False: her dilde metin; liste=True: her dilde metin listesi (kart anahtarları)."""

    deger = ham.get(alan)

    def gecerli(x):
        if liste:
            return isinstance(x, list) and x and all(isinstance(e, str) and e.strip() for e in x)
        return isinstance(x, str) and x.strip()

    if not isinstance(deger, dict) or not all(gecerli(deger.get(d)) for d in DILLER):
        tur = "kelime listesi" if liste else "metin"
        raise _Hata(f"'{alan}' alanında Türkçe ve İngilizce {tur} olmalı (tr, en)")
    return {d: deger[d] for d in DILLER}


def _secim(ham, alan, izinli):
    deger = ham.get(alan)
    if isinstance(deger, (list, dict)) or deger not in izinli:
        raise _Hata(f"'{alan}' şunlardan biri olmalı: {', '.join(map(str, sorted(izinli)))} (yazılan: {ham.get(alan)!r})")
    return ham[alan]


def _kural(ham, dosya):
    taraf = _secim(ham, "taraf", TARAFLAR)
    try:
        kosul = derle(ham.get("kosul"))
    except KosulHatasi as h:
        raise _Hata(f"koşul: {h}") from None

    metinler = {a: _iki_dilli(ham, a) for a in ("baslik", "oneri", "neden")}
    try:
        kullanilan = set(kosul.sinyaller).union(*(alanlar(m) for d in metinler.values() for m in d.values()))
    except SablonHatasi as h:
        raise _Hata(f"metin: {h}") from None
    bilinmeyen = sorted(kullanilan - BILINEN_SINYALLER)
    if bilinmeyen:
        raise _Hata(f"bilinmeyen sinyal: {', '.join(bilinmeyen)}")
    if taraf == "rakip" and any(a.startswith("biz.") for a in kullanilan):
        raise _Hata("'biz.' sinyali kullanan kuralda taraf: iki_taraf olmalı")

    etki = ham.get("dizilis_etkisi") or {}
    if etki and dosya != DIZILIS_DOSYASI:
        raise _Hata(f"dizilis_etkisi yalnız {DIZILIS_DOSYASI} kurallarında kullanılabilir")
    if not isinstance(etki, dict) or not all(isinstance(v, (int, float)) for v in etki.values()):
        raise _Hata("dizilis_etkisi {\"3-5-2\": 0.1} biçiminde olmalı")

    bastirir = ham.get("bastirir") or []
    if not isinstance(bastirir, list) or not all(isinstance(b, str) and b.strip() for b in bastirir):
        raise _Hata("bastirir kural id'lerinden oluşan bir liste olmalı")
    if ham["id"] in bastirir:
        raise _Hata("bastirir: kural kendini bastıramaz")

    yon = ham.get("yon")
    if yon not in (None, "savunma", "hucum"):
        raise _Hata("yon savunma ya da hucum olmalı")

    return Kural(id=ham["id"], kategori=Path(dosya).stem, baslik=metinler["baslik"], taraf=taraf,
                 durum=_secim(ham, "durum", DURUMLAR), yazar=str(ham.get("yazar") or "—"),
                 oncelik=_secim(ham, "oncelik", ONCELIKLER), kosul=kosul, oneri=metinler["oneri"],
                 neden=metinler["neden"], dizilis_etkisi={str(k): float(v) for k, v in etki.items()}, dosya=dosya,
                 bastirir=tuple(bastirir), yon=yon)


def _kart(ham, dosya):
    dizilis = ham.get("dizilis")
    if not isinstance(dizilis, list) or not dizilis or not isinstance(ham.get("konu"), str):
        raise _Hata("kartta 'dizilis' (liste) ve 'konu' olmalı")
    return Kart(id=ham["id"], dizilis=[str(d) for d in dizilis], konu=ham["konu"],
                anahtar=_iki_dilli(ham, "anahtar", liste=True), metin=_iki_dilli(ham, "metin"),
                durum=_secim(ham, "durum", DURUMLAR), yazar=str(ham.get("yazar") or "—"))


def _dosya_oku(yol, okuyucu, kitap_, gorulen):
    sonuc = []
    try:
        kayitlar = yaml.safe_load(yol.read_text(encoding="utf-8")) or []
    except (yaml.YAMLError, OSError, UnicodeDecodeError) as h:
        kitap_.hatalar.append({"dosya": yol.name, "id": None, "mesaj": f"dosya okunamadı: {h}"})
        return sonuc
    if not isinstance(kayitlar, list):
        kitap_.hatalar.append({"dosya": yol.name, "id": None, "mesaj": "dosya bir liste olmalı (her kayıt '- id: ...')"})
        return sonuc

    for ham in kayitlar:
        kid = ham.get("id") if isinstance(ham, dict) else None
        try:
            if not isinstance(kid, str) or not kid.strip():
                raise _Hata("her kaydın bir 'id' alanı olmalı")
            if kid in gorulen:
                raise _Hata(f"bu id daha önce kullanıldı ({gorulen[kid]})")
            sonuc.append(okuyucu(ham, yol.name))
            gorulen[kid] = yol.name
        except _Hata as h:
            kitap_.hatalar.append({"dosya": yol.name, "id": kid, "mesaj": str(h)})
        except Exception as h:                      # beklenmedik biçim: kayıt atlanır, kitap düşmez
            kitap_.hatalar.append({"dosya": yol.name, "id": kid, "mesaj": f"kayıt okunamadı: {h!r}"})
    return sonuc


def _oku(klasor):
    k = Kitap()
    gorulen = {}
    for yol in sorted((klasor / "kurallar").glob("*.yaml")):
        if yol.stem not in KATEGORILER:
            k.hatalar.append({"dosya": yol.name, "id": None,
                              "mesaj": f"bilinmeyen başlık dosyası; dosya adı şunlardan biri olmalı: {', '.join(KATEGORILER)}"})
            continue
        k.kurallar += _dosya_oku(yol, _kural, k, gorulen)
    # bastirir yalnız var olan kuralları gösterebilir (yazım hatası sessizce hiçbir şeyi gizlemesin)
    idler = {r.id for r in k.kurallar}
    for r in [r for r in k.kurallar if set(r.bastirir) - idler]:
        k.hatalar.append({"dosya": r.dosya, "id": r.id,
                          "mesaj": f"bastirir: bilinmeyen kural {', '.join(sorted(set(r.bastirir) - idler))}"})
        k.kurallar.remove(r)
    if (klasor / "kartlar.yaml").exists():
        k.kartlar = _dosya_oku(klasor / "kartlar.yaml", _kart, k, {})
    return k


def _imza(klasor):
    dosyalar = sorted((klasor / "kurallar").glob("*.yaml")) + [klasor / "kartlar.yaml"]
    return tuple((str(y), y.stat().st_mtime_ns) for y in dosyalar if y.exists())


_onbellek, _kilit = {}, threading.Lock()


def kitap(klasor=VARSAYILAN):
    klasor = Path(klasor)
    imza = _imza(klasor)
    with _kilit:
        kayit = _onbellek.get(klasor)
        if kayit is None or kayit[0] != imza:
            kayit = (imza, _oku(klasor))
            _onbellek[klasor] = kayit
    return kayit[1]
