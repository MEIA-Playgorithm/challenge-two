-- The tables of the database. This file is the only place that defines them.
-- PostgreSQL runs it once, when it creates an empty data volume. There is no migration tool.
-- To change a table, edit this file and reset the volume: docker compose down -v, then docker compose up -d --build db.
-- Then fill the tables again with python src/prepare.py from the backend folder.

-- One row for each regular season game.
CREATE TABLE games (
    game_id TEXT NOT NULL,
    game_date TIMESTAMP,
    season_start BIGINT,
    home_team_city TEXT,
    home_team_name TEXT,
    home_team_id TEXT,
    away_team_city TEXT,
    away_team_name TEXT,
    away_team_id TEXT,
    home_score BIGINT,
    away_score BIGINT,
    PRIMARY KEY (game_id)
);

-- The box score of one team in one game.
CREATE TABLE team_games (
    game_id TEXT NOT NULL,
    team_id TEXT NOT NULL,
    opponent_team_id TEXT,
    team_score BIGINT,
    assists DOUBLE PRECISION,
    field_goals_attempted DOUBLE PRECISION,
    field_goals_made DOUBLE PRECISION,
    field_goals_percentage DOUBLE PRECISION,
    three_pointers_attempted DOUBLE PRECISION,
    three_pointers_made DOUBLE PRECISION,
    three_pointers_percentage DOUBLE PRECISION,
    free_throws_attempted DOUBLE PRECISION,
    free_throws_made DOUBLE PRECISION,
    free_throws_percentage DOUBLE PRECISION,
    rebounds_offensive DOUBLE PRECISION,
    rebounds_total DOUBLE PRECISION,
    turnovers DOUBLE PRECISION,
    PRIMARY KEY (game_id, team_id)
);

-- The box score of one player in one game. minutes is a decimal number.
CREATE TABLE player_games (
    game_id TEXT NOT NULL,
    player_id TEXT NOT NULL,
    team_id TEXT,
    opponent_team_id TEXT,
    minutes DOUBLE PRECISION,
    starting_position TEXT,
    points DOUBLE PRECISION,
    assists DOUBLE PRECISION,
    rebounds_total DOUBLE PRECISION,
    steals DOUBLE PRECISION,
    blocks DOUBLE PRECISION,
    turnovers DOUBLE PRECISION,
    field_goals_attempted DOUBLE PRECISION,
    field_goals_made DOUBLE PRECISION,
    three_pointers_attempted DOUBLE PRECISION,
    three_pointers_made DOUBLE PRECISION,
    free_throws_attempted DOUBLE PRECISION,
    free_throws_made DOUBLE PRECISION,
    plus_minus DOUBLE PRECISION,
    PRIMARY KEY (game_id, player_id)
);

-- The features of each game, from the games on earlier days. home_win and home_margin are the targets.
-- diff_plan is the production of the usual rotation of the home team minus the one of the away team, from what is known
-- before the game.
CREATE TABLE game_features (
    game_id TEXT NOT NULL,
    game_date TIMESTAMP,
    season_start BIGINT,
    home_team_id TEXT,
    away_team_id TEXT,
    home_win DOUBLE PRECISION,
    home_margin DOUBLE PRECISION,
    diff_last5_win DOUBLE PRECISION,
    diff_last5_points_for DOUBLE PRECISION,
    diff_last5_points_against DOUBLE PRECISION,
    diff_last5_margin DOUBLE PRECISION,
    diff_last5_assists DOUBLE PRECISION,
    diff_last5_rebounds DOUBLE PRECISION,
    diff_last5_turnovers DOUBLE PRECISION,
    diff_last5_fg_percentage DOUBLE PRECISION,
    diff_last5_three_percentage DOUBLE PRECISION,
    diff_last5_ft_percentage DOUBLE PRECISION,
    diff_last5_effective_fg_percentage DOUBLE PRECISION,
    diff_last5_offensive_rating DOUBLE PRECISION,
    diff_last5_defensive_rating DOUBLE PRECISION,
    diff_last10_win DOUBLE PRECISION,
    diff_last10_points_for DOUBLE PRECISION,
    diff_last10_points_against DOUBLE PRECISION,
    diff_last10_margin DOUBLE PRECISION,
    diff_last10_assists DOUBLE PRECISION,
    diff_last10_rebounds DOUBLE PRECISION,
    diff_last10_turnovers DOUBLE PRECISION,
    diff_last10_fg_percentage DOUBLE PRECISION,
    diff_last10_three_percentage DOUBLE PRECISION,
    diff_last10_ft_percentage DOUBLE PRECISION,
    diff_last10_effective_fg_percentage DOUBLE PRECISION,
    diff_last10_offensive_rating DOUBLE PRECISION,
    diff_last10_defensive_rating DOUBLE PRECISION,
    diff_season_win DOUBLE PRECISION,
    diff_season_points_for DOUBLE PRECISION,
    diff_season_points_against DOUBLE PRECISION,
    diff_season_margin DOUBLE PRECISION,
    diff_season_assists DOUBLE PRECISION,
    diff_season_rebounds DOUBLE PRECISION,
    diff_season_turnovers DOUBLE PRECISION,
    diff_season_fg_percentage DOUBLE PRECISION,
    diff_season_three_percentage DOUBLE PRECISION,
    diff_season_ft_percentage DOUBLE PRECISION,
    diff_season_effective_fg_percentage DOUBLE PRECISION,
    diff_season_offensive_rating DOUBLE PRECISION,
    diff_season_defensive_rating DOUBLE PRECISION,
    home_games_played DOUBLE PRECISION,
    away_games_played DOUBLE PRECISION,
    home_rest_days DOUBLE PRECISION,
    away_rest_days DOUBLE PRECISION,
    home_back_to_back DOUBLE PRECISION,
    away_back_to_back DOUBLE PRECISION,
    diff_previous_win DOUBLE PRECISION,
    diff_previous_margin DOUBLE PRECISION,
    diff_opponent_adjusted_margin DOUBLE PRECISION,
    diff_plan DOUBLE PRECISION,
    diff_missing DOUBLE PRECISION,
    diff_impact DOUBLE PRECISION,
    diff_lineup_value DOUBLE PRECISION,
    diff_elo DOUBLE PRECISION,
    elo_probability DOUBLE PRECISION,
    PRIMARY KEY (game_id)
);

-- The features of each player in each game that he played. The last 3 columns are the targets.
CREATE TABLE player_features (
    game_id TEXT NOT NULL,
    player_id TEXT NOT NULL,
    team_id TEXT,
    game_date TIMESTAMP,
    season_start BIGINT,
    home BIGINT,
    history_count BIGINT,
    rest_days BIGINT,
    points_last5 DOUBLE PRECISION,
    points_last10 DOUBLE PRECISION,
    rebounds_total_last5 DOUBLE PRECISION,
    rebounds_total_last10 DOUBLE PRECISION,
    assists_last5 DOUBLE PRECISION,
    assists_last10 DOUBLE PRECISION,
    steals_last5 DOUBLE PRECISION,
    steals_last10 DOUBLE PRECISION,
    blocks_last5 DOUBLE PRECISION,
    blocks_last10 DOUBLE PRECISION,
    turnovers_last5 DOUBLE PRECISION,
    turnovers_last10 DOUBLE PRECISION,
    field_goals_attempted_last5 DOUBLE PRECISION,
    field_goals_attempted_last10 DOUBLE PRECISION,
    minutes_last5 DOUBLE PRECISION,
    minutes_last10 DOUBLE PRECISION,
    points_decay3 DOUBLE PRECISION,
    points_decay6 DOUBLE PRECISION,
    points_decay12 DOUBLE PRECISION,
    points_decay50 DOUBLE PRECISION,
    rebounds_total_decay3 DOUBLE PRECISION,
    rebounds_total_decay6 DOUBLE PRECISION,
    rebounds_total_decay12 DOUBLE PRECISION,
    rebounds_total_decay50 DOUBLE PRECISION,
    assists_decay3 DOUBLE PRECISION,
    assists_decay6 DOUBLE PRECISION,
    assists_decay12 DOUBLE PRECISION,
    assists_decay50 DOUBLE PRECISION,
    field_goals_attempted_decay3 DOUBLE PRECISION,
    field_goals_attempted_decay6 DOUBLE PRECISION,
    field_goals_attempted_decay12 DOUBLE PRECISION,
    field_goals_attempted_decay50 DOUBLE PRECISION,
    minutes_decay3 DOUBLE PRECISION,
    minutes_decay6 DOUBLE PRECISION,
    minutes_decay12 DOUBLE PRECISION,
    minutes_decay50 DOUBLE PRECISION,
    last_minutes DOUBLE PRECISION,
    minutes_scale DOUBLE PRECISION,
    points_scaled DOUBLE PRECISION,
    rebounds_total_scaled DOUBLE PRECISION,
    assists_scaled DOUBLE PRECISION,
    field_goals_attempted_scaled DOUBLE PRECISION,
    minutes_scaled DOUBLE PRECISION,
    similar_minutes DOUBLE PRECISION,
    last_start DOUBLE PRECISION,
    bench_gap DOUBLE PRECISION,
    same_position_gap DOUBLE PRECISION,
    team_back_to_back DOUBLE PRECISION,
    play_chance DOUBLE PRECISION,
    back_to_back_minutes DOUBLE PRECISION,
    team_minutes DOUBLE PRECISION,
    shots_rate DOUBLE PRECISION,
    free_throws_rate DOUBLE PRECISION,
    opponent_rate DOUBLE PRECISION,
    points DOUBLE PRECISION,
    rebounds_total DOUBLE PRECISION,
    assists DOUBLE PRECISION,
    minutes DOUBLE PRECISION,
    PRIMARY KEY (game_id, player_id)
);

-- The regular season games of the league schedule, with games that are not played yet. tip is HH:MM, US Eastern.
CREATE TABLE schedule (
    game_id TEXT NOT NULL,
    game_date TIMESTAMP,
    season_start BIGINT,
    tip TEXT,
    home_team_id TEXT,
    away_team_id TEXT,
    PRIMARY KEY (game_id)
);

-- The current name of each franchise.
CREATE TABLE teams (
    team_id TEXT NOT NULL,
    city TEXT,
    name TEXT,
    abbr TEXT,
    PRIMARY KEY (team_id)
);

-- The last injury report of a team before the day of a game (before 00:00 US Eastern), one row for each player.
CREATE TABLE injury_reports (
    game_id TEXT NOT NULL,
    game_date TIMESTAMP,
    team_id TEXT NOT NULL,
    person_id TEXT NOT NULL,
    player_name TEXT,
    status TEXT,
    reason TEXT,
    report_time TIMESTAMP,
    PRIMARY KEY (game_id, team_id, person_id)
);

-- The chance that a listed player plays, from the classifier player_availability (docs/AVAILABILITY.md).
CREATE TABLE play_chances (
    game_id TEXT NOT NULL,
    game_date TIMESTAMP,
    team_id TEXT NOT NULL,
    player_id TEXT NOT NULL,
    chance DOUBLE PRECISION,
    PRIMARY KEY (game_id, team_id, player_id)
);

-- The inputs of the classifier player_availability, 1 row for each listed player of each game. played is the answer.
CREATE TABLE play_rows (
    game_id TEXT NOT NULL,
    game_date TIMESTAMP,
    season_start BIGINT,
    team_id TEXT NOT NULL,
    player_id TEXT NOT NULL,
    status TEXT,
    recent_minutes DOUBLE PRECISION,
    played DOUBLE PRECISION,
    status_level DOUBLE PRECISION,
    same_reason DOUBLE PRECISION,
    reason_managed DOUBLE PRECISION,
    last_level DOUBLE PRECISION,
    status_share DOUBLE PRECISION,
    status_share_player DOUBLE PRECISION,
    status_share_team DOUBLE PRECISION,
    back_to_back_share DOUBLE PRECISION,
    missed_games DOUBLE PRECISION,
    absent_last DOUBLE PRECISION,
    days_since_game DOUBLE PRECISION,
    games_in_a_row DOUBLE PRECISION,
    bench_share_last10 DOUBLE PRECISION,
    bench_last DOUBLE PRECISION,
    played_share_last10 DOUBLE PRECISION,
    played_share_season DOUBLE PRECISION,
    career_games DOUBLE PRECISION,
    last_minutes DOUBLE PRECISION,
    minutes_last3 DOUBLE PRECISION,
    minutes_season DOUBLE PRECISION,
    minutes_7_days DOUBLE PRECISION,
    others_minutes DOUBLE PRECISION,
    rank_healthy DOUBLE PRECISION,
    team_rest DOUBLE PRECISION,
    team_games DOUBLE PRECISION,
    gap_top10 DOUBLE PRECISION,
    gap_top6 DOUBLE PRECISION,
    PRIMARY KEY (game_id, team_id, player_id)
);

-- The counts of the injury report files, one row for each season (start year).
CREATE TABLE injury_audit (
    season BIGINT NOT NULL,
    rows BIGINT,
    player_rows BIGINT,
    matched_ids BIGINT,
    games_with_report BIGINT,
    PRIMARY KEY (season)
);

-- The versions of the trained models. Training adds a row; only active changes afterwards. Preparation never empties it.
-- rows holds the row counts of train, validation, final and test. model is the answer of the ML service.
CREATE TABLE model_versions (
    name TEXT NOT NULL,
    version INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    active BOOLEAN NOT NULL,
    data TEXT NOT NULL,
    algorithm TEXT NOT NULL,
    features TEXT[] NOT NULL,
    targets TEXT[] NOT NULL,
    first_season INTEGER NOT NULL,
    validation_season INTEGER NOT NULL,
    test_season INTEGER NOT NULL,
    rows JSONB NOT NULL,
    validation JSONB NOT NULL,
    test JSONB NOT NULL,
    residual_std JSONB NOT NULL,
    model JSONB NOT NULL,
    evidence JSONB NOT NULL,
    PRIMARY KEY (name, version)
);
-- A name has at most 1 active version.
CREATE UNIQUE INDEX ON model_versions (name) WHERE active;

-- The indexes that the backend queries use. The primary keys cover the game_id lookups.
CREATE INDEX ON games (season_start, game_date);
-- The last games of a team before a day (the list of players of a game).
CREATE INDEX ON games (home_team_id, game_date);
CREATE INDEX ON games (away_team_id, game_date);
CREATE INDEX ON player_games (player_id);
CREATE INDEX ON game_features (season_start, game_id);
