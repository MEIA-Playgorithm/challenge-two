-- The 11 new columns of the player features. Read docs/DATA_GUIDE.md, then prepare the data and train again.
ALTER TABLE player_features
    ADD COLUMN IF NOT EXISTS similar_minutes DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS last_start DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS bench_gap DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS same_position_gap DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS team_back_to_back DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS play_chance DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS back_to_back_minutes DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS team_minutes DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS shots_rate DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS free_throws_rate DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS opponent_rate DOUBLE PRECISION;
