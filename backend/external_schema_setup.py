from db import get_connection


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS external_data_sources (
    id SERIAL PRIMARY KEY,
    provider_name VARCHAR(100) NOT NULL UNIQUE,
    base_url TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS external_leagues (
    id SERIAL PRIMARY KEY,
    provider_name VARCHAR(100) NOT NULL,
    external_league_id VARCHAR(100) NOT NULL,
    league_name VARCHAR(255) NOT NULL,
    country VARCHAR(150),
    season VARCHAR(30),
    league_type VARCHAR(100),
    logo_url TEXT,
    raw_data JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(provider_name, external_league_id, season)
);

CREATE TABLE IF NOT EXISTS external_teams (
    id SERIAL PRIMARY KEY,
    provider_name VARCHAR(100) NOT NULL,
    external_team_id VARCHAR(100) NOT NULL,
    team_name VARCHAR(255) NOT NULL,
    country VARCHAR(150),
    city VARCHAR(150),
    founded_year INTEGER,
    venue_name VARCHAR(255),
    logo_url TEXT,
    raw_data JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(provider_name, external_team_id)
);

CREATE TABLE IF NOT EXISTS external_players (
    id SERIAL PRIMARY KEY,
    provider_name VARCHAR(100) NOT NULL,
    external_player_id VARCHAR(100) NOT NULL,
    player_name VARCHAR(255) NOT NULL,
    firstname VARCHAR(150),
    lastname VARCHAR(150),
    age INTEGER,
    birth_date DATE,
    nationality VARCHAR(150),
    height VARCHAR(50),
    weight VARCHAR(50),
    photo_url TEXT,
    primary_position VARCHAR(100),
    raw_data JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(provider_name, external_player_id)
);

CREATE TABLE IF NOT EXISTS external_player_statistics (
    id SERIAL PRIMARY KEY,
    provider_name VARCHAR(100) NOT NULL,
    external_player_id VARCHAR(100) NOT NULL,
    external_team_id VARCHAR(100),
    external_league_id VARCHAR(100),
    season VARCHAR(30),
    competition VARCHAR(100),

    appearances INTEGER DEFAULT 0,
    minutes INTEGER DEFAULT 0,
    rating NUMERIC(6,2),

    goals INTEGER DEFAULT 0,
    assists INTEGER DEFAULT 0,
    shots_total INTEGER DEFAULT 0,
    shots_on_target INTEGER DEFAULT 0,

    passes_total INTEGER DEFAULT 0,
    passes_key INTEGER DEFAULT 0,
    passes_accuracy NUMERIC(6,2),

    tackles_total INTEGER DEFAULT 0,
    interceptions INTEGER DEFAULT 0,
    duels_total INTEGER DEFAULT 0,
    duels_won INTEGER DEFAULT 0,

    dribbles_attempts INTEGER DEFAULT 0,
    dribbles_success INTEGER DEFAULT 0,

    fouls_drawn INTEGER DEFAULT 0,
    fouls_committed INTEGER DEFAULT 0,
    yellow_cards INTEGER DEFAULT 0,
    red_cards INTEGER DEFAULT 0,

    saves INTEGER DEFAULT 0,
    goals_conceded INTEGER DEFAULT 0,
    clean_sheets INTEGER DEFAULT 0,
    penalties_saved INTEGER DEFAULT 0,

    raw_data JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(
        provider_name,
        external_player_id,
        external_team_id,
        external_league_id,
        season
    )
);

CREATE TABLE IF NOT EXISTS external_team_statistics (
    id SERIAL PRIMARY KEY,
    provider_name VARCHAR(100) NOT NULL,
    external_team_id VARCHAR(100) NOT NULL,
    external_league_id VARCHAR(100),
    season VARCHAR(30),

    matches_played INTEGER DEFAULT 0,
    wins INTEGER DEFAULT 0,
    draws INTEGER DEFAULT 0,
    losses INTEGER DEFAULT 0,
    goals_for INTEGER DEFAULT 0,
    goals_against INTEGER DEFAULT 0,
    clean_sheets INTEGER DEFAULT 0,

    raw_data JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(provider_name, external_team_id, external_league_id, season)
);

CREATE TABLE IF NOT EXISTS external_sync_jobs (
    id SERIAL PRIMARY KEY,
    provider_name VARCHAR(100) NOT NULL,
    sync_type VARCHAR(100) NOT NULL,
    sync_status VARCHAR(50) NOT NULL DEFAULT 'pending',

    target_league_id VARCHAR(100),
    target_team_id VARCHAR(100),
    target_player_id VARCHAR(100),
    season VARCHAR(30),

    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMP,
    inserted_count INTEGER DEFAULT 0,
    updated_count INTEGER DEFAULT 0,
    error_message TEXT,
    raw_response JSONB
);

CREATE TABLE IF NOT EXISTS player_external_mapping (
    id SERIAL PRIMARY KEY,
    local_player_id INTEGER,
    provider_name VARCHAR(100) NOT NULL,
    external_player_id VARCHAR(100) NOT NULL,
    local_player_name VARCHAR(255),
    external_player_name VARCHAR(255),
    confidence_score NUMERIC(6,2) DEFAULT 100,
    is_confirmed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(provider_name, external_player_id)
);

CREATE TABLE IF NOT EXISTS team_external_mapping (
    id SERIAL PRIMARY KEY,
    local_team_name VARCHAR(255),
    provider_name VARCHAR(100) NOT NULL,
    external_team_id VARCHAR(100) NOT NULL,
    external_team_name VARCHAR(255),
    confidence_score NUMERIC(6,2) DEFAULT 100,
    is_confirmed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(provider_name, external_team_id)
);

CREATE INDEX IF NOT EXISTS idx_external_leagues_provider
ON external_leagues(provider_name);

CREATE INDEX IF NOT EXISTS idx_external_leagues_country
ON external_leagues(country);

CREATE INDEX IF NOT EXISTS idx_external_teams_provider
ON external_teams(provider_name);

CREATE INDEX IF NOT EXISTS idx_external_teams_name
ON external_teams(team_name);

CREATE INDEX IF NOT EXISTS idx_external_players_provider
ON external_players(provider_name);

CREATE INDEX IF NOT EXISTS idx_external_players_name
ON external_players(player_name);

CREATE INDEX IF NOT EXISTS idx_external_player_stats_player
ON external_player_statistics(provider_name, external_player_id);

CREATE INDEX IF NOT EXISTS idx_external_player_stats_team
ON external_player_statistics(provider_name, external_team_id);

CREATE INDEX IF NOT EXISTS idx_external_player_stats_league
ON external_player_statistics(provider_name, external_league_id);

CREATE INDEX IF NOT EXISTS idx_external_sync_jobs_provider
ON external_sync_jobs(provider_name);

CREATE INDEX IF NOT EXISTS idx_external_sync_jobs_status
ON external_sync_jobs(sync_status);

INSERT INTO external_data_sources (
    provider_name,
    base_url,
    is_active,
    description
)
VALUES (
    'API_FOOTBALL',
    'https://v3.football.api-sports.io',
    TRUE,
    'Ana harici futbol veri sağlayıcı. Lig, takım, oyuncu ve istatistik verileri için kullanılacak.'
)
ON CONFLICT (provider_name)
DO UPDATE SET
    base_url = EXCLUDED.base_url,
    is_active = EXCLUDED.is_active,
    description = EXCLUDED.description,
    updated_at = CURRENT_TIMESTAMP;
"""


def setup_external_schema():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(SCHEMA_SQL)

        connection.commit()

        print("✅ Harici futbol veri mimarisi başarıyla kuruldu.")
        print("✅ external_* tabloları hazır.")
        print("✅ API_FOOTBALL veri sağlayıcı kaydı oluşturuldu.")

    except Exception as error:
        if connection:
            connection.rollback()

        print("❌ Harici futbol veri mimarisi kurulurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    setup_external_schema()