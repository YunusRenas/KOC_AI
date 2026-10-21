"""Oyuncunun gollerinin maç içindeki anlamı (saf hesaplama, girdi DataFrame).

Her gol için maçtaki skor akışı yeniden kurulur (dakika + uzatma, eşitlikte olay sırası):
  - takımın kaçıncı golü (1., 2., ...)
  - eşitleyen gol: golden önce takım 1 geride, sonra berabere
  - öne geçiren gol: golden önce berabere, sonra önde
  - galibiyet golü: takım kazandı ve bu gol, rakibin final skorunun bir fazlasına getiren gol
    (o andan sonra takım bir daha yakalanmadı)
  - "skor değiştiren" = eşitleyen + öne geçiren (maçın o anki sonucunu değiştiren gol)
Kendi kalesine goller skor akışına girer (skoru artan takıma yazılır) ama oyuncuya sayılmaz.
"""

import pandas as pd


GOL_TURLERI = ("goal", "own_goal")


def gol_dokumu(olaylar, maclar, player_id):
    """olaylar: oyuncunun gol attığı maçlardaki TÜM goller (iki takım), sütunlar:
         source, match_id, id, team_ref, type, minute, added, player_id, penalty
       maclar: source, match_id, team_ref (oyuncunun takımı), date, opponent_name, goals_for, goals_against
    """

    ozet = {"goals": 0, "penalty": 0, "non_penalty": 0, "first_team_goal": 0, "second_team_goal": 0,
            "equalizers": 0, "go_ahead": 0, "winners": 0, "score_changing": 0, "unordered": 0}
    goller = []

    if olaylar.empty or maclar.empty:
        return {"summary": ozet, "goals": goller, "matches": 0}

    olaylar = olaylar[olaylar.type.isin(GOL_TURLERI)]

    for m in maclar.itertuples():
        mac = olaylar[(olaylar.source == m.source) & (olaylar.match_id == m.match_id)]
        benim = mac[(mac.type == "goal") & (mac.player_id == player_id) & (mac.team_ref == m.team_ref)]

        if benim.empty:
            continue

        # Dakikası bilinmeyen gol varsa sıra kurulamaz: gol sayılır, bağlamı sayılmaz
        if mac.minute.isna().any():
            n = len(benim)
            ozet["goals"] += n
            ozet["penalty"] += int(benim.penalty.sum())
            ozet["unordered"] += n
            continue

        sirali = mac.assign(added=mac.added.fillna(0)).sort_values(["minute", "added", "id"])
        biz = rakip = 0
        final_rakip = int(m.goals_against) if pd.notna(m.goals_against) else None
        kazandi = pd.notna(m.goals_for) and pd.notna(m.goals_against) and m.goals_for > m.goals_against

        for g in sirali.itertuples():
            if g.team_ref != m.team_ref:
                rakip += 1
                continue

            biz += 1
            if not (g.type == "goal" and g.player_id == player_id):
                continue

            once_biz, once_rakip = biz - 1, rakip
            esitleyen = once_biz + 1 == once_rakip
            one_geciren = once_biz == once_rakip
            galibiyet = bool(kazandi and final_rakip is not None and biz == final_rakip + 1)

            ozet["goals"] += 1
            ozet["penalty"] += int(bool(g.penalty))
            ozet["first_team_goal"] += int(biz == 1)
            ozet["second_team_goal"] += int(biz == 2)
            ozet["equalizers"] += int(esitleyen)
            ozet["go_ahead"] += int(one_geciren)
            ozet["winners"] += int(galibiyet)
            ozet["score_changing"] += int(esitleyen or one_geciren)

            goller.append({
                "date": m.date, "opponent": m.opponent_name, "minute": int(g.minute), "added": int(g.added),
                "penalty": bool(g.penalty), "team_goal_no": biz, "score_after": f"{biz}-{rakip}",
                "equalizer": esitleyen, "go_ahead": one_geciren, "winner": galibiyet,
            })

    ozet["non_penalty"] = ozet["goals"] - ozet["penalty"]
    return {"summary": ozet, "goals": goller, "matches": int(maclar.match_id.nunique())}
