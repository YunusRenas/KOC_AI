"""Genel ölçüm katmanı (8.8): "kaç şut, kaç faul, geçen sezon kaçıncı, evinde son 5 maç" gibi sayısal sorular.

Her soru için ayrı araç yazmak yerine tek özet hesaplanır; soru yalnız dönemi (son N maç / bu sezon / geçen sezon),
sahayı (ev / deplasman) ve gösterilecek ölçütleri seçer. Bu modül saf hesaptır: veritabanı araclar.py'de okunur.
"""

from collections import Counter


def sec_donem(maclar, donem):
    """maclar: takımın maç satırları. donem: current | previous. Dönen: (sezon, lig, o sezonun lig maçları).

    Sezon kimliği başlangıç yılıdır. Kupa satırları (tm:CL gibi) lig sayılmaz; o sezon lig yoksa veri yok denir,
    kupa maçları lig sezonu gibi gösterilmez.
    """

    sezonlar = sorted({m["season"] for m in maclar if m["season"] is not None}, reverse=True)
    sira = 0 if donem == "current" else 1
    if len(sezonlar) <= sira:
        return None, None, []

    sezon = sezonlar[sira]
    ligler = Counter(m["competition_ref"] for m in maclar
                     if m["season"] == sezon and m["competition_ref"] and not m["competition_ref"].startswith("tm:"))
    if not ligler:
        return None, None, []

    lig = ligler.most_common(1)[0][0]
    return sezon, lig, [m for m in maclar if m["season"] == sezon and m["competition_ref"] == lig]


def geriden_kazandi(mac, olaylar):
    """Takım geriye düştükten sonra kazandı mı? olaylar: [(team_ref, tür, dakika, uzatma)].

    Kendi kalesine gol, kaydın yazıldığı takımın lehinedir (FotMob'da 1670/1670 skor tutuyor). Olaylar maçın skoruyla
    tutmuyorsa sıralama güvenilir değildir: None (bilinmiyor) döner, tahmin edilmez.
    """

    biz, rakip = mac["team_ref"], mac["opponent_ref"]
    bizim = sum(o[0] == biz for o in olaylar)
    onlarin = sum(o[0] == rakip for o in olaylar)
    if bizim != mac["goals_for"] or onlarin != mac["goals_against"]:
        return None

    fark, geride = 0, False
    for takim, _, dakika, uzatma in sorted(olaylar, key=lambda o: (o[2], o[3] or 0)):
        fark += 1 if takim == biz else -1
        geride = geride or fark < 0
    return geride and mac["goals_for"] > mac["goals_against"]


def _ortalama(degerler, basamak=2):
    return round(sum(degerler) / len(degerler), basamak) if degerler else None


def olcum_ozeti(maclar, faul=None, kart=None, gol=None):
    """Seçilen maçların bütün ölçümleri. Hepsi yalnız verisi olan maçlardan; kaç maça dayandığı da döner.

    faul: {(kaynak, maç, team_ref): faul sayısı}; kart: [(kaynak, maç, team_ref, tür)];
    gol: {(kaynak, maç): [(team_ref, tür, dakika, uzatma)]}. Gol olayı olmayan golsüz maç da bilinir.
    """

    faul, kart, gol = faul or {}, kart or [], gol or {}
    biz_mi = {(m["source"], m["match_id"]): m["team_ref"] for m in maclar}

    def sayi(alan):
        return [float(m[alan]) for m in maclar if m.get(alan) is not None]

    # Yalnız iki takımın faul sayısı da olan maçlar: pay ancak böyle hesaplanır
    faul_ciftleri = [(faul[(m["source"], m["match_id"], m["team_ref"])], faul[(m["source"], m["match_id"], m["opponent_ref"])])
                     for m in maclar if (m["source"], m["match_id"], m["team_ref"]) in faul
                     and (m["source"], m["match_id"], m["opponent_ref"]) in faul]
    faul_bizim, faul_rakip = sum(a for a, _ in faul_ciftleri), sum(b for _, b in faul_ciftleri)

    kartlar = Counter(t for k, mid, takim, t in kart if biz_mi.get((k, mid)) == takim)
    geriden = [geriden_kazandi(m, gol.get((m["source"], m["match_id"]), [])) for m in maclar]
    sut, sut_rakip, xg, xg_rakip = sayi("shots_for"), sayi("shots_against"), sayi("xg_for"), sayi("xg_against")
    w = sum(m["goals_for"] > m["goals_against"] for m in maclar)
    d = sum(m["goals_for"] == m["goals_against"] for m in maclar)

    return {
        "matches": len(maclar), "w": w, "d": d, "l": len(maclar) - w - d, "points": 3 * w + d,
        "clean_sheets": sum(m["goals_against"] == 0 for m in maclar),
        "goals_for": int(sum(m["goals_for"] for m in maclar)), "goals_against": int(sum(m["goals_against"] for m in maclar)),
        "xg_for_avg": _ortalama(xg), "xg_against_avg": _ortalama(xg_rakip), "xg_matches": len(xg),
        "shots_for_total": int(sum(sut)) if sut else None, "shots_for_avg": _ortalama(sut, 1),
        "shots_against_avg": _ortalama(sut_rakip, 1), "shots_matches": len(sut),
        "possession_avg": _ortalama(sayi("possession"), 1),
        "fouls_total": int(faul_bizim) if faul_ciftleri else None,
        "fouls_avg": _ortalama([a for a, _ in faul_ciftleri], 1),
        "fouls_against_avg": _ortalama([b for _, b in faul_ciftleri], 1),
        "foul_share": round(100 * faul_bizim / (faul_bizim + faul_rakip)) if faul_bizim + faul_rakip else None,
        "foul_matches": len(faul_ciftleri),
        "yellow_cards": kartlar["yellow"], "red_cards": kartlar["red"] + kartlar["second_yellow"],
        "comeback_wins": sum(g is True for g in geriden), "comeback_matches": sum(g is not None for g in geriden),
    }


def lig_sirasi(satirlar, team_ref):
    """satirlar: [(team_ref, attığı, yediği)] bir lig sezonunun bütün maçları. Sıra: puan → averaj → atılan gol.
    Maç sonuçlarından hesaplanır: puan silme cezaları ve ligin özel eşitlik kuralları bilinmez."""

    tablo = {}
    for takim, attigi, yedigi in satirlar:
        t = tablo.setdefault(takim, {"p": 0, "av": 0, "a": 0, "o": 0})
        t["p"] += 3 if attigi > yedigi else 1 if attigi == yedigi else 0
        t["av"] += attigi - yedigi
        t["a"] += attigi
        t["o"] += 1

    if team_ref not in tablo:
        return None
    sira = sorted(tablo, key=lambda k: (tablo[k]["p"], tablo[k]["av"], tablo[k]["a"]), reverse=True)
    return {"rank": sira.index(team_ref) + 1, "teams": len(tablo), "points": tablo[team_ref]["p"], "played": tablo[team_ref]["o"]}
