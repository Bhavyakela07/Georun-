-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS postgis;
-- Note: h3-pg extension may need to be installed separately
-- For development, we'll use H3 indexing at the application level via Python h3 package
-- and store h3 indexes as VARCHAR(15)

-- Create enum types
CREATE TYPE battle_status AS ENUM ('pending', 'active', 'resolved', 'expired');
CREATE TYPE run_status AS ENUM ('active', 'paused', 'completed', 'abandoned');

-- Users table
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    weight_kg FLOAT DEFAULT 70.0,
    height_cm FLOAT DEFAULT 170.0,
    age INTEGER DEFAULT 25,
    gender VARCHAR(10) DEFAULT 'other',
    avatar_color VARCHAR(7) DEFAULT '#00ff88',
    total_distance_km FLOAT DEFAULT 0.0,
    total_runs INTEGER DEFAULT 0,
    total_calories FLOAT DEFAULT 0.0,
    territories_held INTEGER DEFAULT 0,
    battles_won INTEGER DEFAULT 0,
    battles_lost INTEGER DEFAULT 0,
    xp_points INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Territory cells table (H3 hex grid)
CREATE TABLE territory_cells (
    id SERIAL PRIMARY KEY,
    h3_index VARCHAR(15) UNIQUE NOT NULL,
    owner_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    captured_at TIMESTAMPTZ DEFAULT NOW(),
    capture_count INTEGER DEFAULT 1,
    defense_points INTEGER DEFAULT 10,
    xp_value INTEGER DEFAULT 10,
    center_lat DOUBLE PRECISION NOT NULL,
    center_lng DOUBLE PRECISION NOT NULL,
    geom GEOMETRY(POLYGON, 4326)
);

CREATE INDEX idx_territory_h3 ON territory_cells (h3_index);
CREATE INDEX idx_territory_owner ON territory_cells (owner_id);
CREATE INDEX idx_territory_geom ON territory_cells USING GIST (geom);

-- Runs table
CREATE TABLE runs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    status run_status DEFAULT 'active',
    start_time TIMESTAMPTZ DEFAULT NOW(),
    end_time TIMESTAMPTZ,
    distance_km FLOAT DEFAULT 0.0,
    duration_min FLOAT DEFAULT 0.0,
    avg_pace_min_per_km FLOAT,
    avg_heart_rate INTEGER,
    calories_burned FLOAT DEFAULT 0.0,
    elevation_gain_m FLOAT DEFAULT 0.0,
    territories_captured INTEGER DEFAULT 0,
    route_geojson JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_runs_user ON runs (user_id);
CREATE INDEX idx_runs_status ON runs (status);

-- Run points (GPS breadcrumbs)
CREATE TABLE run_points (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES runs(id) ON DELETE CASCADE,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    h3_index VARCHAR(15),
    accuracy FLOAT,
    speed FLOAT,
    altitude FLOAT,
    heart_rate INTEGER,
    recorded_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_run_points_run ON run_points (run_id);

-- Battles table
CREATE TABLE battles (
    id SERIAL PRIMARY KEY,
    challenger_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    defender_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    territory_h3 VARCHAR(15) NOT NULL,
    status battle_status DEFAULT 'pending',
    challenger_distance FLOAT DEFAULT 0.0,
    defender_distance FLOAT DEFAULT 0.0,
    winner_id INTEGER REFERENCES users(id),
    started_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ DEFAULT (NOW() + INTERVAL '24 hours'),
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_battles_challenger ON battles (challenger_id);
CREATE INDEX idx_battles_defender ON battles (defender_id);
CREATE INDEX idx_battles_status ON battles (status);
CREATE INDEX idx_battles_territory ON battles (territory_h3);

-- Run-territory captures (many-to-many)
CREATE TABLE run_territory_captures (
    id SERIAL PRIMARY KEY,
    run_id INTEGER REFERENCES runs(id) ON DELETE CASCADE,
    territory_h3 VARCHAR(15) NOT NULL,
    captured_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_rtc_run ON run_territory_captures (run_id);
