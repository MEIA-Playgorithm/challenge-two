-- The schema changes of 31 December 2026: the value of a player (docs/MODELS.md) and the chance to play
-- (docs/AVAILABILITY.md). It adds 3 columns and 1 table, and it removes nothing.
-- The first 2 columns are from 30 December. It is safe to run it twice.
ALTER TABLE game_features ADD COLUMN IF NOT EXISTS diff_missing DOUBLE PRECISION;
ALTER TABLE game_features ADD COLUMN IF NOT EXISTS diff_impact DOUBLE PRECISION;
ALTER TABLE game_features ADD COLUMN IF NOT EXISTS diff_lineup_value DOUBLE PRECISION;

CREATE TABLE IF NOT EXISTS play_chances (
    game_id TEXT NOT NULL,
    game_date TIMESTAMP,
    team_id TEXT NOT NULL,
    player_id TEXT NOT NULL,
    chance DOUBLE PRECISION,
    PRIMARY KEY (game_id, team_id, player_id)
);
