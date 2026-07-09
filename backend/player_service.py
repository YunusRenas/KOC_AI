from db import get_connection
from psycopg2.extras import RealDictCursor


def oyuncu_ara(oyuncu_adi):
    conn = get_connection()

    try:
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        sorgu = """
        SELECT
            p.id,
            p.full_name,
            p.age,
            p.height_cm,
            p.weight_kg,
            p.preferred_foot,
            p.primary_position,
            p.secondary_position,
            p.market_value_eur,
            p.data_reliability_score,

            c.name AS nationality,
            t.name AS team_name,
            l.name AS league_name,

            s.season,
            s.competition,
            s.appearances,
            s.starts,
            s.minutes_played,
            s.goals,
            s.assists,
            s.shots,
            s.shots_on_target,
            s.key_passes,
            s.successful_dribbles,
            s.pass_accuracy,
            s.tackles,
            s.interceptions,
            s.clearances,
            s.aerial_duels_won,
            s.xg,
            s.xa

        FROM players p
        LEFT JOIN countries c ON p.nationality_id = c.id
        LEFT JOIN teams t ON p.current_team_id = t.id
        LEFT JOIN leagues l ON t.league_id = l.id
        LEFT JOIN player_stats s ON p.id = s.player_id
        WHERE p.full_name ILIKE %s
        LIMIT 1;
        """

        cursor.execute(sorgu, (f"%{oyuncu_adi}%",))
        oyuncu = cursor.fetchone()

        cursor.close()
        return oyuncu

    finally:
        conn.close()