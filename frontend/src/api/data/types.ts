// Real data: no algorithm. The backend reads these items from its tables.

// Real data. Pages: Home, Season, Predict, Plan, Trades.
export type SeasonGame = {
  game_id: string;
  date: string;
  home: boolean;
  opponent_id: string;
  team_score: number;
  opponent_score: number;
  // prototype: tip time and overtime flag (the real TeamSeason route has neither)
  tip?: string;
  overtime?: boolean;
};

// Real data. Pages: Home, Season (Results), header chip.
export type TeamSeason = {
  season_start: number;
  team_id: string;
  games: SeasonGame[];
  // prototype: team names, the real app reads them from its own table
  teams?: Record<string, { city: string; name: string; abbr: string }>;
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
// The other parts of GamePlayer come from ridge, the availability model and the player roles.
export type PlayerFacts = {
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
  note?: string | null; // prototype: "Joined by trade from Chicago" and similar
};

// Real data: the real box score of a played game. Page: Season (game review).
export type BoxScorePlayer = {
  player_id: string;
  name: string;
  played: boolean;
  minutes: number;
  points: number;
  rebounds: number;
  assists: number;
};

// Real data. Page: Season (game review).
export type GameBoxScore = { game_id: string; team_id: string; players: BoxScorePlayer[] };

// Real data. Page: Home (service and model status).
export type Health = {
  status: string;
  version: string;
  services: { ml: boolean; decisions: boolean; database: boolean };
  models: Record<string, boolean>;
};

// Real data (the list of trained models). Page: Models.
export type ModelSummary = {
  name: string;
  table: string;
  features: string[];
  target: string[];
  technique: string;
  parameters: Record<string, unknown>;
  task: string;
  split: { column: string; validation: number; test: number };
  rows: Record<string, number>;
  validation: Record<string, number>;
  test: Record<string, number>;
};

// Real data. Page: Models (train a model).
export type TrainingSpec = { name: string; data: string; target: string[]; model: string; parameters: Record<string, unknown> };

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
