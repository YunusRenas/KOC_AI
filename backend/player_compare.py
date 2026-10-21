"""İki oyuncunun birbirine göre artıları ve eksileri (saf hesaplama).

FotMob yüzdelik dilimleri oyuncunun kendi liginde ve pozisyonunda hesaplanır; farklı pozisyondaki
iki oyuncuda dilim kıyası yanıltır. Bu yüzden aynı pozisyon grubunda dilim farkı, farklı
gruplarda 90 dakika başına ham değer oranı kullanılır.
"""

ESIK_DILIM = 15          # bu kadar dilim farkı "belirgin"
ESIK_ORAN = 1.25         # farklı pozisyonda ham değerde %25 fark "belirgin"
TERS = {"dribbled_past", "goals_conceded", "dispossessed", "fouls"}   # düşük olan iyi


def _deger(istatistik, ham):
    if istatistik is None:
        return None
    if ham:
        return istatistik.get("per90") if istatistik.get("per90") is not None else istatistik.get("value")
    return istatistik.get("pct90") if istatistik.get("pct90") is not None else istatistik.get("pct")


def artilar_eksiler(a, b, anahtarlar, ayni_pozisyon=True, limit=4):
    """a, b: {istatistik_anahtarı: {value, per90, pct, pct90}}. A'nın B'ye göre artı ve eksileri.

    Dönen: {"pros": [{key, a, b}], "cons": [...]} (farkın büyüğünden küçüğüne)
    """

    artilar, eksiler = [], []

    for k in anahtarlar:
        va, vb = _deger((a or {}).get(k), not ayni_pozisyon), _deger((b or {}).get(k), not ayni_pozisyon)
        if va is None or vb is None:
            continue

        if ayni_pozisyon:
            fark = va - vb
            belirgin = abs(fark) >= ESIK_DILIM
            guc = abs(fark)
        else:
            if max(va, vb) <= 0:
                continue
            oran = max(va, vb) / max(min(va, vb), 1e-9)
            fark = va - vb
            belirgin = oran >= ESIK_ORAN
            guc = oran

        if not belirgin:
            continue

        # Dilimler FotMob'da zaten "yüksek = iyi"; ham değerde ters istatistikler çevrilir
        iyi = fark > 0 if (ayni_pozisyon or k not in TERS) else fark < 0
        (artilar if iyi else eksiler).append({"key": k, "a": va, "b": vb, "_g": guc})

    def sirala(liste):
        return [{x: v for x, v in s.items() if x != "_g"} for s in sorted(liste, key=lambda s: -s["_g"])[:limit]]

    return {"pros": sirala(artilar), "cons": sirala(eksiler), "basis": "percentile" if ayni_pozisyon else "per90"}
