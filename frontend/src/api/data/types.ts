// Real data: no algorithm. The backend reads these items from its tables.
// The model versions and the chance to play (a backend rule) are here too.
import type { Algorithm, Evidence } from "../common";

// Real data. Pages: Home, Season, Predict, Plan, Trades.
export type SeasonGame = {
  game_id: string;
  date: string;
  home: boolean;
  opponent_id: string;
  team_score: number;
  opponent_score: number;
  tip: string | null; // the start time, US Eastern
  overtime: boolean;
};

// Real data. Pages: Home, Season (Results), header chip.
export type TeamSeason = {
  season_start: number;
  team_id: string;
  games: SeasonGame[];
  teams: Record<string, { city: string; name: string; abbr: string }>;
};

// Real data. Page: Season (Roster).
export type RosterPlayer = {
  player_id: string;
  name: string;
  position: string | null;
  games: number;
  starts: number;
  minutes: number;
  points: number;
  rebounds: number;
  assists: number;
  last_game_date: string;
};

// Real data. Page: Season (Roster).
export type TeamRoster = { season_start: number; team_id: string; before: string; players: RosterPlayer[] };

// Real data: the facts of one player before a game. Pages: Predict, Plan, Trades.
// The other parts of GamePlayer come from ridge and the chance to play rule.
export type PlayerFacts = {
  joined: boolean; // the coach added him: his last game was for another team
  margin_value: number | null; // points that he moves the margin in 48 minutes: plus-minus, box score and usual minutes
  player_id: string;
  name: string;
  position: string;
  age: number | null;
  minutes: number | null;
  points: number | null;
  rebounds: number | null;
  assists: number | null;
  fatigue: number;
  days_since_last_game: number | null;
  form: number;
  status: string | null;
  status_reason: string | null;
  cutoff: string;
};

// Backend rule: a player listed Out or Doubtful does not play (0), every other listed player plays (1).
// A lock of the coach wins. The availability part of GamePlayer. Pages: Predict, Plan, Player.
// play_chance: 0 to 1, null for a player who just joined.
export type PlayerAvailability = { availability: number; missed_games: number; play_chance?: number | null };

// The rule scored on one game. Page: Season (Prediction errors).
export type AvailabilityErrors = { hits: number; total: number; played: number };

// The rule summed over one game. Part of GameRead. Page: Plan (Matchup).
export type GameAvailability = { likely: number; listed: number; out: string[] };

// Real data. Page: Home (service and model status).
export type Health = {
  status: string;
  version: string;
  services: { ml: boolean; decisions: boolean; database: boolean };
  models: Record<string, boolean>;
};

// Linear regression and ridge: one trained version of a model. The backend saves, versions and activates them.
// Page: Models.
export type ModelVersion = {
  name: string;
  version: number;
  created_at: string;
  active: boolean;
  data: string;
  algorithm: Algorithm;
  features: string[];
  targets: string[];
  first_season: number; // season start years: training runs from first_season to the season before validation_season
  validation_season: number;
  test_season: number;
  rows: { train: number; validation: number; final: number; test: number };
  validation: Record<string, number>; // mae_<target>, rmse_<target>, r2_<target> and mean_mae
  test: Record<string, number>;
  residual_std: Record<string, number>;
  model: {
    algorithm: Algorithm;
    features: string[];
    targets: string[];
    feature_means: number[];
    intercepts: number[];
    coefficients: number[][]; // one row for each target
  };
  evidence: Evidence[]; // one entry for each target; empty for a version with no evidence
};

// Real data. Page: Data (Catalogue).
export type CatalogueSource = {
  name: string;
  size_bytes: number;
  files: { path: string; size_bytes: number; column_count: number; table: string | null }[];
};

// Real data. Page: Data.
export type InjuryAudit = {
  season: number;
  rows: number;
  player_rows: number;
  matched_ids: number;
  games_with_report: number;
};

// Real data. Page: Data (Raw, Processed, Features).
export type Table = { name: string; columns: { name: string; dtype: string }[]; file?: string };

// Real data. Page: Data (Raw, Processed, Features).
export type TableSummary = {
  name: string;
  row_count: number;
  file?: string;
  columns: { name: string; dtype: string; missing_count: number; missing_share: number }[];
};

// Real data. Page: Data (Raw, Processed, Features).
export type TablePage = {
  name: string;
  total: number;
  limit: number;
  offset: number;
  columns: string[];
  rows: (string | number | boolean | null)[][];
};

// Real data. Page: Player. One game of the replay season, seen from the player's team.
export type PlayerGame = {
  game_id: string;
  date: string;
  team_id: string;
  opponent_id: string | null;
  home: boolean | null;
  team_score: number | null;
  opponent_score: number | null;
  start: boolean;
  played: boolean;
  minutes: number;
  points: number;
  rebounds: number;
  assists: number;
};

// Real data. Page: Player. Per game averages of one earlier regular season with one team.
export type PlayerSeason = {
  season_start: number;
  team_id: string;
  games: number;
  minutes: number;
  points: number;
  rebounds: number;
  assists: number;
  fg_pct: number | null;
  three_pct: number | null;
  plus_minus: number;
};

// Real data. Page: Player. A line about the player in an injury report before a game.
export type PlayerReport = { game_id: string; date: string; status: string; reason: string };

// Real data. Page: Player. Everything known about a player before the replay point.
// games and reports are of one season: the replay season, or an earlier one picked on the page.
export type PlayerHistory = {
  player_id: string;
  name: string;
  position: string | null;
  birth: string | null;
  age: number | null;
  before: string;
  season_start: number; // the season of games and reports
  games: PlayerGame[];
  seasons: PlayerSeason[];
  reports: PlayerReport[];
};

// Real data: what each player of a team did in a played game. Page: Look back.
export type BoxScoreLine = {
  player_id: string;
  name: string;
  played: boolean;
  minutes: number;
  points: number;
  rebounds: number;
  assists: number;
  // An older backend does not send the rest.
  steals?: number;
  blocks?: number;
  turnovers?: number;
  field_goals_made?: number;
  field_goals_attempted?: number;
  three_pointers_made?: number;
  three_pointers_attempted?: number;
  free_throws_made?: number;
  free_throws_attempted?: number;
  plus_minus?: number;
};
export type BoxScore = { game_id: string; team_id: string; players: BoxScoreLine[] };
