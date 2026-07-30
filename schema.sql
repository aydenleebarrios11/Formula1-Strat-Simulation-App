-- F1 Strategy Replay — Postgres schema
-- Source: FastF1 (2022-2025 seasons, ground-effect regulation era)

CREATE TABLE circuits (
    circuit_id      SERIAL PRIMARY KEY,
    name            TEXT NOT NULL,
    country         TEXT NOT NULL,
    location        TEXT
);

CREATE TABLE races (
    race_id         SERIAL PRIMARY KEY,
    season          SMALLINT NOT NULL,
    round           SMALLINT NOT NULL,
    circuit_id      INTEGER NOT NULL REFERENCES circuits(circuit_id),
    name            TEXT NOT NULL,
    event_date      DATE NOT NULL,
    UNIQUE (season, round)     -- Because there is only one (ex: Monaco GP) per season 
);

CREATE TABLE sessions (
    session_id      SERIAL PRIMARY KEY,
    race_id         INTEGER NOT NULL REFERENCES races(race_id),
    session_type    TEXT NOT NULL CHECK (session_type IN ('FP1','FP2','FP3','Q','SQ','R')),
    session_date    TIMESTAMPTZ,
    UNIQUE (race_id, session_type)
);

CREATE TABLE teams (
    team_id         SERIAL PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE
);

CREATE TABLE drivers (
    driver_id       SERIAL PRIMARY KEY,
    code            CHAR(3) NOT NULL UNIQUE,   -- e.g. VER, HAM
    driver_number   SMALLINT,
    first_name      TEXT,
    last_name       TEXT
);

-- Drivers change teams between (and occasionally within) seasons
CREATE TABLE driver_team_season (
    driver_id       INTEGER NOT NULL REFERENCES drivers(driver_id),
    team_id         INTEGER NOT NULL REFERENCES teams(team_id),
    season          SMALLINT NOT NULL,
    PRIMARY KEY (driver_id, season)
);

CREATE TABLE laps (
    lap_id          BIGSERIAL PRIMARY KEY,
    session_id      INTEGER NOT NULL REFERENCES sessions(session_id),
    driver_id       INTEGER NOT NULL REFERENCES drivers(driver_id),
    lap_number      SMALLINT NOT NULL,
    lap_time_ms     INTEGER,               -- NULL for in/out laps with no valid time
    sector1_ms      INTEGER,
    sector2_ms      INTEGER,
    sector3_ms      INTEGER,
    compound        TEXT CHECK (compound IN ('SOFT','MEDIUM','HARD','INTERMEDIATE','WET','UNKNOWN')),
    tyre_life       SMALLINT,              -- laps on this tyre, including prior sessions
    stint_number    SMALLINT,
    position        SMALLINT,
    track_status    TEXT,                  -- FastF1 raw code, e.g. '1' (clear), '2' (yellow), '4' (SC), '5' (red), '6'/'7' (VSC)
    is_pit_out_lap  BOOLEAN NOT NULL DEFAULT FALSE,
    is_pit_in_lap   BOOLEAN NOT NULL DEFAULT FALSE,
    is_accurate     BOOLEAN NOT NULL DEFAULT TRUE,  -- FastF1's own IsAccurate flag
    UNIQUE (session_id, driver_id, lap_number)
);

CREATE INDEX idx_laps_session_driver ON laps(session_id, driver_id);
CREATE INDEX idx_laps_compound ON laps(compound);

CREATE TABLE pit_stops (
    pit_stop_id     BIGSERIAL PRIMARY KEY,
    session_id      INTEGER NOT NULL REFERENCES sessions(session_id),
    driver_id       INTEGER NOT NULL REFERENCES drivers(driver_id),
    lap_number      SMALLINT NOT NULL,
    duration_ms     INTEGER NOT NULL,      -- pit lane time loss, circuit-specific
    UNIQUE (session_id, driver_id, lap_number)
);

CREATE TABLE results (
    session_id      INTEGER NOT NULL REFERENCES sessions(session_id),
    driver_id       INTEGER NOT NULL REFERENCES drivers(driver_id),
    grid_position   SMALLINT,
    finish_position SMALLINT,
    points          NUMERIC(4,1),
    status          TEXT,                  -- Finished, DNF, DSQ, etc.
    PRIMARY KEY (session_id, driver_id)
);

-- Fitted degradation model coefficients, one row per (circuit, compound).
-- Populated offline by the model-fitting job, read by the sim engine at request time.
CREATE TABLE degradation_models (
    circuit_id      INTEGER NOT NULL REFERENCES circuits(circuit_id),
    compound        TEXT NOT NULL,
    season_range    TEXT NOT NULL,         -- e.g. '2022-2025', regulation era the fit is valid for
    base_pace_ms    INTEGER NOT NULL,
    deg_slope_ms    NUMERIC NOT NULL,      -- ms lost per lap of tyre age
    deg_curvature   NUMERIC,               -- optional quadratic term
    fitted_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (circuit_id, compound, season_range)
);

CREATE TABLE pit_loss_models (
    circuit_id      INTEGER PRIMARY KEY REFERENCES circuits(circuit_id),
    median_loss_ms  INTEGER NOT NULL,
    sample_size     INTEGER NOT NULL,
    fitted_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE weather (
    session_id      INTEGER PRIMARY KEY REFERENCES sessions(session_id),
    air_temp_c      NUMERIC(3,1) NOT NULL,
    track_temp_c    NUMERIC(3,1) NOT NULL,
    humidity_pct    SMALLINT CHECK (humidity_pct BETWEEN 0 AND 100),
    is_raining      BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX idx_races_circuit ON races(circuit_id);
CREATE INDEX idx_sessions_race ON sessions(race_id);
CREATE INDEX idx_driver_team_season_team ON driver_team_season(team_id);