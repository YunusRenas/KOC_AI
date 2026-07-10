from db import get_connection


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS external_player_team_memberships (
    id SERIAL PRIMARY KEY,

    provider_name VARCHAR(100) NOT NULL,
    external_team_id VARCHAR(100) NOT NULL,
    external_player_id VARCHAR(100) NOT NULL,

    player_name VARCHAR(255),
    team_name VARCHAR(255),
    season VARCHAR(30),

    squad_number INTEGER,
    squad_position VARCHAR(100),

    raw_data JSONB,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(provider_name, external_team_id, external_player_id, season)
);

CREATE INDEX IF NOT EXISTS idx_external_player_memberships_provider
ON external_player_team_memberships(provider_name);

CREATE INDEX IF NOT EXISTS idx_external_player_memberships_team
ON external_player_team_memberships(provider_name, external_team_id);

CREATE INDEX IF NOT EXISTS idx_external_player_memberships_player
ON external_player_team_memberships(provider_name, external_player_id);
"""


def setup_external_player_membership_schema():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(SCHEMA_SQL)
        connection.commit()

        print("✅ external_player_team_memberships tablosu hazır.")

    except Exception as error:
        if connection:
            connection.rollback()

        print("❌ Oyuncu takım üyelik tablosu kurulurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    setup_external_player_membership_schema()