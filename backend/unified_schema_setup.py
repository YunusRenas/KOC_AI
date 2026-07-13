from db import get_connection


def setup_unified_football_schema():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_data_sources (
                id SERIAL PRIMARY KEY,
                source_code VARCHAR(100) NOT NULL UNIQUE,
                source_name VARCHAR(255) NOT NULL,
                source_type VARCHAR(100),
                description TEXT,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_countries (
                id SERIAL PRIMARY KEY,
                country_name VARCHAR(255) NOT NULL,
                country_code VARCHAR(50),
                region_name VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(country_name)
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_competitions (
                id SERIAL PRIMARY KEY,
                competition_name VARCHAR(255) NOT NULL,
                country_id INTEGER REFERENCES unified_countries(id),
                competition_type VARCHAR(100),
                tier_level INTEGER,
                gender VARCHAR(50),
                season_format VARCHAR(100),
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_teams (
                id SERIAL PRIMARY KEY,
                team_name VARCHAR(255) NOT NULL,
                short_name VARCHAR(255),
                country_id INTEGER REFERENCES unified_countries(id),
                founded_year INTEGER,
                team_type VARCHAR(100),
                logo_url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_players (
                id SERIAL PRIMARY KEY,
                player_name VARCHAR(255) NOT NULL,
                display_name VARCHAR(255),
                firstname VARCHAR(255),
                lastname VARCHAR(255),
                date_of_birth VARCHAR(50),
                birth_country_id INTEGER REFERENCES unified_countries(id),
                nationality_country_id INTEGER REFERENCES unified_countries(id),
                gender VARCHAR(50),
                height VARCHAR(50),
                weight VARCHAR(50),
                preferred_foot VARCHAR(50),
                primary_position VARCHAR(100),
                detailed_position VARCHAR(100),
                image_url TEXT,
                data_quality_level INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_external_mappings (
                id SERIAL PRIMARY KEY,
                source_id INTEGER NOT NULL REFERENCES unified_data_sources(id),
                entity_type VARCHAR(100) NOT NULL,
                unified_entity_id INTEGER NOT NULL,
                external_id VARCHAR(255) NOT NULL,
                external_name VARCHAR(255),
                raw_data JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(source_id, entity_type, external_id)
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_player_team_history (
                id SERIAL PRIMARY KEY,
                player_id INTEGER NOT NULL REFERENCES unified_players(id),
                team_id INTEGER REFERENCES unified_teams(id),
                competition_id INTEGER REFERENCES unified_competitions(id),
                season VARCHAR(50),
                start_date VARCHAR(50),
                end_date VARCHAR(50),
                jersey_number VARCHAR(50),
                is_current BOOLEAN DEFAULT FALSE,
                source_id INTEGER REFERENCES unified_data_sources(id),
                raw_data JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_player_season_stats (
                id SERIAL PRIMARY KEY,
                player_id INTEGER NOT NULL REFERENCES unified_players(id),
                team_id INTEGER REFERENCES unified_teams(id),
                competition_id INTEGER REFERENCES unified_competitions(id),
                season VARCHAR(50),
                position_group VARCHAR(100),
                appearances INTEGER,
                starts INTEGER,
                minutes_played NUMERIC,
                goals NUMERIC,
                assists NUMERIC,
                yellow_cards NUMERIC,
                red_cards NUMERIC,
                shots NUMERIC,
                shots_on_target NUMERIC,
                passes_attempted NUMERIC,
                passes_completed NUMERIC,
                pass_accuracy NUMERIC,
                tackles NUMERIC,
                interceptions NUMERIC,
                clearances NUMERIC,
                blocks NUMERIC,
                xg NUMERIC,
                xa NUMERIC,
                source_id INTEGER REFERENCES unified_data_sources(id),
                data_quality_level INTEGER DEFAULT 1,
                raw_data JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_player_market_values (
                id SERIAL PRIMARY KEY,
                player_id INTEGER NOT NULL REFERENCES unified_players(id),
                market_value NUMERIC,
                currency VARCHAR(20),
                market_value_date VARCHAR(50),
                source_id INTEGER REFERENCES unified_data_sources(id),
                raw_data JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_player_transfers (
                id SERIAL PRIMARY KEY,
                player_id INTEGER NOT NULL REFERENCES unified_players(id),
                from_team_id INTEGER REFERENCES unified_teams(id),
                to_team_id INTEGER REFERENCES unified_teams(id),
                transfer_date VARCHAR(50),
                transfer_fee NUMERIC,
                currency VARCHAR(20),
                transfer_type VARCHAR(100),
                source_id INTEGER REFERENCES unified_data_sources(id),
                raw_data JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_matches (
                id SERIAL PRIMARY KEY,
                competition_id INTEGER REFERENCES unified_competitions(id),
                season VARCHAR(50),
                match_date VARCHAR(50),
                home_team_id INTEGER REFERENCES unified_teams(id),
                away_team_id INTEGER REFERENCES unified_teams(id),
                home_score INTEGER,
                away_score INTEGER,
                match_status VARCHAR(100),
                source_id INTEGER REFERENCES unified_data_sources(id),
                raw_data JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_match_events (
                id SERIAL PRIMARY KEY,
                match_id INTEGER REFERENCES unified_matches(id),
                player_id INTEGER REFERENCES unified_players(id),
                team_id INTEGER REFERENCES unified_teams(id),
                event_type VARCHAR(100),
                minute INTEGER,
                second INTEGER,
                x_location NUMERIC,
                y_location NUMERIC,
                event_outcome VARCHAR(100),
                source_id INTEGER REFERENCES unified_data_sources(id),
                raw_data JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS unified_import_logs (
                id SERIAL PRIMARY KEY,
                source_id INTEGER REFERENCES unified_data_sources(id),
                import_type VARCHAR(100),
                status VARCHAR(100),
                file_name TEXT,
                records_found INTEGER DEFAULT 0,
                records_inserted INTEGER DEFAULT 0,
                records_updated INTEGER DEFAULT 0,
                error_message TEXT,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                finished_at TIMESTAMP
            );
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_players_name
            ON unified_players(player_name);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_players_position
            ON unified_players(primary_position);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_teams_name
            ON unified_teams(team_name);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_competitions_name
            ON unified_competitions(competition_name);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_external_mappings_lookup
            ON unified_external_mappings(source_id, entity_type, external_id);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_player_stats_player
            ON unified_player_season_stats(player_id);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_player_stats_season
            ON unified_player_season_stats(season);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_player_team_history_player
            ON unified_player_team_history(player_id);
            """
        )

        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_unified_player_team_history_team
            ON unified_player_team_history(team_id);
            """
        )

        connection.commit()

        print("✅ Unified Football Data schema başarıyla hazırlandı.")
        print("✅ unified_data_sources")
        print("✅ unified_countries")
        print("✅ unified_competitions")
        print("✅ unified_teams")
        print("✅ unified_players")
        print("✅ unified_external_mappings")
        print("✅ unified_player_team_history")
        print("✅ unified_player_season_stats")
        print("✅ unified_player_market_values")
        print("✅ unified_player_transfers")
        print("✅ unified_matches")
        print("✅ unified_match_events")
        print("✅ unified_import_logs")

    except Exception as error:
        if connection:
            connection.rollback()

        print("❌ Unified Football Data schema kurulurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    setup_unified_football_schema()