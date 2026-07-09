from db import get_connection


def per90(deger, dakika):
    if dakika is None or dakika <= 0:
        return 0

    return float(deger or 0) / dakika * 90


def yorum_olustur(skor):
    if skor >= 85:
        return "Oyuncu profili hedef oyuncuya çok benzer."
    elif skor >= 75:
        return "Oyuncu profili hedef oyuncuya yakın."
    elif skor >= 65:
        return "Oyuncuda bazı benzer özellikler var."
    else:
        return "Benzerlik sınırlı, detaylı karşılaştırma gerekir."


def benzer_oyunculari_bul(player_id, limit=5):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                p.id,
                p.full_name,
                t.name AS team_name,
                ps.season,
                ps.competition,
                ps.minutes_played,
                ps.goals,
                ps.assists,
                ps.xg,
                ps.xa
            FROM player_stats ps
            JOIN players p ON ps.player_id = p.id
            LEFT JOIN teams t ON p.current_team_id = t.id
            WHERE p.id = %s
            ORDER BY
                CASE
                    WHEN COALESCE(ps.xg, 0) > 0 OR COALESCE(ps.xa, 0) > 0 THEN 0
                    ELSE 1
                END,
                ps.season DESC
            LIMIT 1;
            """,
            (player_id,)
        )

        hedef = cursor.fetchone()

        if hedef is None:
            cursor.close()
            return []

        (
            hedef_id,
            hedef_ad,
            hedef_takim,
            hedef_sezon,
            hedef_lig,
            hedef_dakika,
            hedef_gol,
            hedef_asist,
            hedef_xg,
            hedef_xa
        ) = hedef

        hedef_dakika = hedef_dakika or 0
        hedef_gol90 = per90(hedef_gol, hedef_dakika)
        hedef_asist90 = per90(hedef_asist, hedef_dakika)
        hedef_xg90 = per90(hedef_xg, hedef_dakika)
        hedef_xa90 = per90(hedef_xa, hedef_dakika)
        hedef_katki90 = hedef_gol90 + hedef_asist90

        cursor.execute(
            """
            SELECT
                p.id,
                p.full_name,
                t.name AS team_name,
                ps.minutes_played,
                ps.goals,
                ps.assists,
                ps.xg,
                ps.xa
            FROM player_stats ps
            JOIN players p ON ps.player_id = p.id
            LEFT JOIN teams t ON p.current_team_id = t.id
            WHERE p.id <> %s
            AND ps.season = %s
            AND ps.competition = %s
            AND COALESCE(ps.minutes_played, 0) > 300
            LIMIT 1000;
            """,
            (
                hedef_id,
                hedef_sezon,
                hedef_lig
            )
        )

        adaylar = cursor.fetchall()
        cursor.close()

        benzerler = []

        for aday in adaylar:
            (
                aday_id,
                aday_ad,
                aday_takim,
                aday_dakika,
                aday_gol,
                aday_asist,
                aday_xg,
                aday_xa
            ) = aday

            aday_dakika = aday_dakika or 0

            aday_gol90 = per90(aday_gol, aday_dakika)
            aday_asist90 = per90(aday_asist, aday_dakika)
            aday_xg90 = per90(aday_xg, aday_dakika)
            aday_xa90 = per90(aday_xa, aday_dakika)
            aday_katki90 = aday_gol90 + aday_asist90

            fark = 0

            fark += abs(hedef_xg90 - aday_xg90) * 30
            fark += abs(hedef_xa90 - aday_xa90) * 30
            fark += abs(hedef_gol90 - aday_gol90) * 20
            fark += abs(hedef_asist90 - aday_asist90) * 15
            fark += abs(hedef_katki90 - aday_katki90) * 10

            benzerlik_skoru = round(max(0, 100 - fark), 2)

            benzerler.append(
                {
                    "id": aday_id,
                    "full_name": aday_ad,
                    "team_name": aday_takim,
                    "similarity_score": benzerlik_skoru,
                    "comment": yorum_olustur(benzerlik_skoru),
                    "season": hedef_sezon,
                    "competition": hedef_lig
                }
            )

        benzerler = sorted(
            benzerler,
            key=lambda x: x["similarity_score"],
            reverse=True
        )

        return benzerler[:limit]

    except Exception as e:
        print("Benzer oyuncular hesaplanırken hata oluştu:")
        print(repr(e))
        return []

    finally:
        conn.close()