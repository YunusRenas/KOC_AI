from db import get_connection


def setup_sportmonks_player_cache_schema():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sportmonks_cached_players (
                id SERIAL PRIMARY KEY,
                provider_name VARCHAR(50) NOT NULL DEFAULT 'SPORTMONKS',
                external_player_id VARCHAR(100) NOT NULL,
                player_name VARCHAR(255),
                display_name VARCHAR(255),
                common_name VARCHAR(255),
                firstname VARCHAR(255),
                lastname VARCHAR(255),
                country_id VARCHAR(100),
                nationality_id VARCHAR(100),
                date_of_birth VARCHAR(50),
                gender VARCHAR(50),
                height VARCHAR(50),
                weight VARCHAR(50),
                image_url TEXT,
                position_id VARCHAR(100),
                detailed_position_id VARCHAR(100),
                raw_data JSONB,
                last_synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(provider_name, external_player_id)
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sportmonks_cached_squads (
                id SERIAL PRIMARY KEY,
                provider_name VARCHAR(50) NOT NULL DEFAULT 'SPORTMONKS',
                external_squad_id VARCHAR(100) NOT NULL,
                external_team_id VARCHAR(100) NOT NULL,
                external_player_id VARCHAR(100) NOT NULL,
                transfer_id VARCHAR(100),
                position_id VARCHAR(100),
                detailed_position_id VARCHAR(100),
                start_date VARCHAR(50),
                end_date VARCHAR(50),
                captain BOOLEAN,
                jersey_number VARCHAR(50),
                raw_data JSONB,
                last_synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(provider_name, external_squad_id)
            );
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sportmonks_cached_players_external_id
            ON sportmonks_cached_players(external_player_id);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sportmonks_cached_players_name
            ON sportmonks_cached_players(player_name);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sportmonks_cached_squads_team_id
            ON sportmonks_cached_squads(external_team_id);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sportmonks_cached_squads_player_id
            ON sportmonks_cached_squads(external_player_id);
            """
        )

        connection.commit()

        print("✅ Sportmonks oyuncu/kadro cache tabloları hazırlandı.")
        print("✅ sportmonks_cached_players")
        print("✅ sportmonks_cached_squads")

    except Exception as error:
        if connection:
            connection.rollback()

        print("❌ Sportmonks oyuncu/kadro schema kurulurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    setup_sportmonks_player_cache_schema()