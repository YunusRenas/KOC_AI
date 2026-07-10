from db import get_connection


def setup_sportmonks_cache_schema():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sportmonks_cached_leagues (
                id SERIAL PRIMARY KEY,
                provider_name VARCHAR(50) NOT NULL DEFAULT 'SPORTMONKS',
                external_league_id VARCHAR(100) NOT NULL,
                league_name VARCHAR(255),
                league_type VARCHAR(100),
                country_id VARCHAR(100),
                country_name VARCHAR(255),
                logo_url TEXT,
                raw_data JSONB,
                last_synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(provider_name, external_league_id)
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sportmonks_cached_teams (
                id SERIAL PRIMARY KEY,
                provider_name VARCHAR(50) NOT NULL DEFAULT 'SPORTMONKS',
                external_team_id VARCHAR(100) NOT NULL,
                team_name VARCHAR(255),
                short_code VARCHAR(50),
                country_id VARCHAR(100),
                country_name VARCHAR(255),
                founded_year INTEGER,
                logo_url TEXT,
                venue_id VARCHAR(100),
                raw_data JSONB,
                last_synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(provider_name, external_team_id)
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sportmonks_cache_sync_logs (
                id SERIAL PRIMARY KEY,
                sync_type VARCHAR(100) NOT NULL,
                provider_name VARCHAR(50) NOT NULL DEFAULT 'SPORTMONKS',
                status VARCHAR(50) NOT NULL,
                records_found INTEGER DEFAULT 0,
                records_inserted_or_updated INTEGER DEFAULT 0,
                error_message TEXT,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                finished_at TIMESTAMP
            );
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sportmonks_cached_leagues_external_id
            ON sportmonks_cached_leagues(external_league_id);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_sportmonks_cached_teams_external_id
            ON sportmonks_cached_teams(external_team_id);
            """
        )

        connection.commit()

        print("✅ Sportmonks cache tabloları hazırlandı.")
        print("✅ sportmonks_cached_leagues")
        print("✅ sportmonks_cached_teams")
        print("✅ sportmonks_cache_sync_logs")

    except Exception as error:
        if connection:
            connection.rollback()

        print("❌ Sportmonks cache schema kurulurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    setup_sportmonks_cache_schema()