"""Kural koşulları için küçük, güvenli dil.

    rakip.korner_gol_payi >= 0.25 ve rakip.siniflanan_gol >= 6
    rakip.en_cok_dizilis içinde ["4-4-2", "4-2-3-1"] veya değil (biz.guc_farki < 0)

Metin Python ifadesi olarak ayrıştırılır (ast) ama ÇALIŞTIRILMAZ: yalnız karşılaştırma, bağlaç,
sabit ve `rakip.x` / `biz.x` sinyal adlarına izin verilir; değerlendirme bu modülün kendi kodudur.

Üç değerli mantık: koşuldaki bir sinyal yoksa ya da değeri None ise sonuç None ("veri yok").
  yanlış ve ?  = yanlış      doğru veya ? = doğru      değil ? = ?
"""

import ast
import operator
import re


class KosulHatasi(ValueError):
    pass


KOKLER = {"rakip", "biz"}

# Tırnak dışında Türkçe bağlaçlar ve Unicode işaretler Python karşılıklarına
_KELIMELER = [(r"\bveya\b", " or "), (r"\bve\b", " and "), (r"\bde[gğ]il\b", " not "), (r"\bi[cç]inde\b", " in ")]
_ISARETLER = {"≥": ">=", "≤": "<=", "≠": "!="}
_TIRNAK = re.compile(r"(\"[^\"]*\"|'[^']*')")

_KARSILASTIRMA = {ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Lt: operator.lt, ast.LtE: operator.le,
                  ast.Eq: operator.eq, ast.NotEq: operator.ne,
                  ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b}
_IZINLI = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.USub, ast.Compare,
           ast.Attribute, ast.Name, ast.Constant, ast.List, ast.Tuple, ast.Load, *_KARSILASTIRMA)

_YOK = object()        # "veri yok" — None değerli sabitle karışmasın
EN_DERIN = 60          # iç içe ifade sınırı: değerlendirme özyinelemeli, derin ağaç yığını taşırmasın


def _onisle(metin):
    parcalar = _TIRNAK.split(metin)
    for i in range(0, len(parcalar), 2):            # çift sıralar tırnak dışı
        p = parcalar[i]
        for isaret, karsilik in _ISARETLER.items():
            p = p.replace(isaret, karsilik)
        for desen, karsilik in _KELIMELER:
            p = re.sub(desen, karsilik, p, flags=re.IGNORECASE)
        parcalar[i] = p
    return "".join(parcalar).strip()


def _sinyal_adi(dugum):
    if not (isinstance(dugum, ast.Attribute) and isinstance(dugum.value, ast.Name)):
        raise KosulHatasi("sinyal adı 'rakip.ad' ya da 'biz.ad' biçiminde olmalı")
    if dugum.value.id not in KOKLER or dugum.attr.startswith("_"):
        raise KosulHatasi(f"bilinmeyen sinyal kökü: {dugum.value.id}.{dugum.attr}")
    return f"{dugum.value.id}.{dugum.attr}"


class Kosul:
    def __init__(self, metin, agac):
        self.metin = metin
        self._agac = agac
        self.sinyaller = frozenset(_sinyal_adi(d) for d in ast.walk(agac) if isinstance(d, ast.Attribute))

    def degerlendir(self, sinyaller):
        sonuc = self._deger(self._agac.body, sinyaller)
        return None if sonuc is _YOK else sonuc

    def _deger(self, d, s):
        if isinstance(d, ast.Constant):
            return d.value
        if isinstance(d, (ast.List, ast.Tuple)):
            return [self._deger(e, s) for e in d.elts]
        if isinstance(d, ast.Attribute):
            deger = s.get(_sinyal_adi(d))
            return _YOK if deger is None else deger
        if isinstance(d, ast.UnaryOp):
            x = self._deger(d.operand, s)
            if x is _YOK:
                return _YOK
            if isinstance(d.op, ast.Not):
                return not x
            try:
                return -x
            except TypeError:                               # ör. -metin
                return _YOK
        if isinstance(d, ast.BoolOp):
            degerler = [self._deger(e, s) for e in d.values]
            belirleyici = isinstance(d.op, ast.Or)          # veya: bir doğru yeter; ve: bir yanlış yeter
            if any(x is not _YOK and bool(x) is belirleyici for x in degerler):
                return belirleyici
            return _YOK if any(x is _YOK for x in degerler) else not belirleyici
        if isinstance(d, ast.Compare):
            sol = self._deger(d.left, s)
            for op, sag_dugum in zip(d.ops, d.comparators):
                sag = self._deger(sag_dugum, s)
                if sol is _YOK or sag is _YOK:
                    return _YOK
                try:
                    if not _KARSILASTIRMA[type(op)](sol, sag):
                        return False
                except TypeError:                           # ör. metin >= sayı
                    return _YOK
                sol = sag
            return True
        raise KosulHatasi(f"izin verilmeyen ifade: {type(d).__name__}")    # derle() buraya düşürmez


def _derinlik(agac):
    en, yigin = 0, [(agac, 1)]
    while yigin:
        dugum, d = yigin.pop()
        en = max(en, d)
        yigin.extend((c, d + 1) for c in ast.iter_child_nodes(dugum))
    return en


def derle(metin):
    if not isinstance(metin, str) or not metin.strip():
        raise KosulHatasi("koşul boş")
    try:
        agac = ast.parse(_onisle(metin), mode="eval")
    except SyntaxError as hata:
        raise KosulHatasi(f"koşul okunamadı: {hata.msg}") from None
    except (RecursionError, MemoryError):
        raise KosulHatasi("koşul çok derin iç içe") from None
    if _derinlik(agac) > EN_DERIN:
        raise KosulHatasi(f"koşul çok derin iç içe (en fazla {EN_DERIN} düzey)")

    # Ad yalnız "kök.sinyal" içinde geçebilir: tek başına "rakip" ya da "x" yasak
    kok_adlari = {id(d.value) for d in ast.walk(agac) if isinstance(d, ast.Attribute)}
    for dugum in ast.walk(agac):
        if not isinstance(dugum, _IZINLI):
            raise KosulHatasi(f"izin verilmeyen ifade: {type(dugum).__name__}")
        if isinstance(dugum, ast.Name) and (dugum.id not in KOKLER or id(dugum) not in kok_adlari):
            raise KosulHatasi(f"sinyal adı 'rakip.ad' ya da 'biz.ad' biçiminde olmalı: {dugum.id}")

    return Kosul(metin, agac)
