// Response and request shapes from docs/SPEC_V2.md section 5. Keep them in step with the spec.
// Fields marked "prototype" are not in the spec: the mock layer adds them so the screens can
// show facts (team names, dates) that the real backend would give through another route.

export type Lock = "out" | "starter";
export type Locks = Record<string, Lock>;
export type ProfileName = "scoring" | "rebounding" | "balanced" | "playmaking";
export type Weights = { points: number; rebounds: number; assists: number };
export type Profile = ProfileName | Weights;
export type StatLine = { points: number; rebounds: number; assists: number };
export type Range = { value: number; low: number; high: number };

export type ApiError = { detail: string };

// Season and health

export type Health = {
  status: string;
  version: string;
  services: { ml: boolean; decisions: boolean; database: boolean };
  models: Record<string, boolean>;
};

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

export type TeamSeason = {
  season_start: number;
  team_id: string;
  games: SeasonGame[];
  // prototype: team names, the real app reads them from its own table
  teams?: Record<string, { city: string; name: string; abbr: string }>;
};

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

export type TeamRoster = { season_start: number; team_id: string; before: string; players: RosterPlayer[] };

// Predictions

export type Driver = { feature: string; label: string; log_odds: number };

export type WinChance = {
  game_id: string;
  home: boolean;
  win_probability: number;
  technique: string;
  cutoff: string;
  drivers: Driver[];
  intercept?: number; // prototype: base log odds, so the drivers add up on screen
};

export type GamePlayer = {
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
  availability: number;
  prediction: { points: number; rebounds: number; assists: number; source: "model" | "average" } | null;
  spread: StatLine | null;
  status: string | null;
  status_reason: string | null;
  cutoff: string;
  minutes_prediction: Range | null;
  ranges: { points: Range; rebounds: Range; assists: Range } | null;
  value_per_minute: number | null;
  role: string | null;
  note?: string | null; // prototype: "Joined by trade from Chicago" and similar
};

export type GamePlayers = {
  game_id: string;
  team_id: string;
  date: string;
  technique: string;
  players: GamePlayer[];
  report_time?: string | null; // prototype: time of the injury report that was read
};

export type BoxScorePlayer = {
  player_id: string;
  name: string;
  played: boolean;
  minutes: number;
  points: number;
  rebounds: number;
  assists: number;
};

export type GameBoxScore = { game_id: string; team_id: string; players: BoxScorePlayer[] };

export type PredictionErrorGame = {
  game_id: string;
  date: string;
  opponent_id: string;
  home: boolean;
  win_chance: number;
  won: boolean;
  correct: boolean;
  log_loss: number;
  brier: number;
  stats: { points: number; rebounds: number; assists: number; players: number };
  availability: { hits: number; total: number; played: number };
};

export type PredictionErrors = {
  team_id: string;
  game_result_technique: string;
  player_technique: string;
  games: PredictionErrorGame[];
};

export type ExpectedWins = {
  wins_so_far: number;
  games_played: number;
  games_left: number;
  games: { game_id: string; date: string; opponent_id: string; home: boolean; win_chance: number }[];
  mean: number;
  simulated_mean: number;
  std: number;
  interval: { low: number; high: number };
  distribution: { wins: number; exact: number; simulated: number }[];
  max_difference: number;
  simulations: number;
  seed: number;
  seconds: number;
  sigma: number;
  target_probability: number | null;
  // actual_final_wins is removed on purpose (spec section 5): it must never reach the screen.
};

// Decisions

export type PlanRequest = {
  locks: Locks;
  profile: Profile;
  rho: number;
  seeds: 1 | 10;
  availability_threshold: number;
  max_rotation?: number;
  caps?: Record<string, number>; // most minutes per player, from the 3-game plan
};

export type PlanPlayer = {
  player_id: string;
  name: string;
  position: string;
  production: number;
  availability: number;
  predicted_minutes: number;
  value_per_minute: number;
  tired: boolean;
  can_start: boolean;
};

export type GamePlan = {
  starters: { player_id: string; slot: string }[];
  minutes: { player_id: string; minutes: number }[];
  objective: number;
  feasible: boolean;
  seconds: number;
  history: number[];
};

export type PlanLimits = {
  total: number;
  min_player: number;
  max_player: number;
  min_rotation: number;
  max_rotation: number;
  max_tired: number;
  min_starter: number;
  step: number;
};

export type PlanResult = {
  lock_error: string | null;
  players: PlanPlayer[];
  plan: GamePlan | null;
  limits: PlanLimits;
  seeds: { mean: number; spread: number; feasible_share: number } | null; // 10 GA runs with seeds 42 to 51
  contingencies: { player_id: string; plan: GamePlan; value_change: number }[];
  rule_plans: { name: string; objective: number }[];
  notice: string | null; // a rule the plan had to bend, such as who may start
  // The genetic algorithm run (the decisions service, seed 42) and the greedy check. The plan is the better one.
  ga: { objective: number; feasible: boolean; seconds: number; first_feasible: number | null; settings: Record<string, number> } | null;
  greedy_value: number | null;
  solver: "ga" | "greedy" | null;
};

export type SubstitutionsRequest = {
  locks: Locks;
  profile: Profile;
  rho: number;
  availability_threshold: number;
  max_rotation?: number;
  caps?: Record<string, number>;
};

export type SubstitutionsResult = {
  lock_error: string | null;
  error: string | null;
  block_minutes: number;
  blocks: number;
  contexts: string[];
  paths: { context: string; lineups: string[][] }[];
  expected_value: number;
  states: number;
  seconds: number;
  max_states: number;
  fallback: string | null; // set when the MDP passed max_states and the grid shows the timeline rule
};

// Priorities, trades and roles

export type Stat = "points" | "rebounds" | "assists";
export type AhpRequest = { pairs: { a: Stat; b: Stat; value: number }[] };
export type Priorities = { name: string; weights: Weights; cr: number; consistent: boolean };

export type TradeRequest = { team_id: string; game_id: string; out: string[]; in: string[]; profile: Profile };
export type TradeResult = { before: PlanResult; after: PlanResult; value_change: number };

export type PlayerRoles = {
  roles: { role: string; centre: Record<string, number> }[];
  players: { player_id: string; name: string; role: string; x: number; y: number }[];
};

// Models and data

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

export type Evidence = {
  model: string;
  baselines: { name: string; metrics: Record<string, number>; gap_interval: [number, number] | null }[];
  tuning: { parameters: Record<string, unknown>; fold_a: number; fold_b: number; mean: number }[];
  calibration: { bins: { predicted: number; observed: number; n: number }[]; ece: number } | null;
  curves: { confusion: number[][]; roc: [number, number][]; pr: [number, number][] } | null;
  residuals: { predicted: number; residual: number; date: string }[] | null;
  leakage: { test: string; passed: boolean; detail: string }[];
  ablation: { group: string; score: number }[];
  coefficients: { feature: string; value: number }[] | null;
  forward: { metrics: Record<string, number>; games: number; frozen: Record<string, unknown> } | null;
};

export type CatalogueSource = {
  name: string;
  size_bytes: number;
  files: { path: string; size_bytes: number; column_count: number; table: string | null }[];
};

export type Table = { name: string; columns: { name: string; dtype: string }[]; file?: string };

export type TableSummary = {
  name: string;
  row_count: number;
  file?: string;
  columns: { name: string; dtype: string; missing_count: number; missing_share: number }[];
};

export type TablePage = {
  name: string;
  total: number;
  limit: number;
  offset: number;
  columns: string[];
  rows: (string | number | boolean | null)[][];
};

export type InjuryAudit = {
  season: number;
  rows: number;
  player_rows: number;
  matched_ids: number;
  games_with_report: number;
};

export type TrainingSpec = { name: string; data: string; target: string[]; model: string; parameters: Record<string, unknown> };

// Proposed, not in spec section 5: the Review view needs the plan value of the real minutes.
export type GameReview = {
  game_id: string;
  overtime: boolean;
  plan: PlanResult;
  profile: Profile; // the priorities of the plan reviewed
  real_minutes: { player_id: string; minutes: number; started: boolean }[];
  plan_value: number; // our objective: the plan is best by construction
  real_value: number;
  // The real output of this game per player per minute, times each side's minutes (the real side scaled to 240).
  output: { plan: number; real: number; guessed_minutes: number }; // guessed: plan minutes of players who did not play, shared among the others
};

// Proposed, not in spec section 5: GET /season/{team_id}/games/{game_id}/game-read.
// The chain of the two courses: the predictions (ML) give the matchup needs, the needs become AHP
// weights, the planner builds the plan with them, and the win model scores the plan.
export type GameReason = { need: Stat; title: string; detail: string; judgment: number };

// Proposed: POST /season/{team_id}/games/{game_id}/plan/win-chance. The coach's own plan, scored by the
// same win model and the same matchup needs as the model plan.
export type PlanScoreRequest = { locks: Locks; profile: Profile; max_rotation: number; caps?: Record<string, number> };

export type PlanScore = {
  request: PlanScoreRequest;
  result: PlanResult;
  fit: number; // plan value under the matchup weights, against the balanced plan (0.03 = 3% more)
  plan_log_odds: number; // the push of this plan on the win chance
  win_probability: number | null; // null when there is no plan
};

export type GameRead = {
  game_id: string;
  win: WinChance; // the game result model, before any plan
  availability: { likely: number; listed: number; out: string[] };
  team_line: { us: StatLine; them: StatLine | null };
  reasons: GameReason[];
  pairs: { a: Stat; b: Stat; value: number }[]; // the AHP judgments the reasons give
  priorities: Priorities;
  options: { name: ProfileName | "matchup"; score: PlanScore }[]; // the model plan (matchup weights) first, then the fixed profiles
  smallest_rotation: number | null; // the fewest players whose minute caps fill 240 minutes
  plan_edge: number; // log odds per 100% more matchup value than the balanced plan (an assumed lever)
};

// Proposed: GET /season/{team_id}/games/{game_id}/play-by-play. The real play-by-play of a played game.
export type PlayEvent = {
  period: number;
  seconds_left: number; // in the period
  elapsed: number; // seconds since tip-off
  kind: string; // 2pt, 3pt, freethrow, rebound, turnover, foul, sub_in, sub_out, timeout, period, ...
  side: "us" | "them" | null;
  person_id: string;
  description: string;
  score_us: number;
  score_them: number;
  shot: { x: number; y: number; made: boolean } | null; // half court, tenths of feet from the basket
};

export type PlayByPlay = {
  game_id: string;
  names: Record<string, string>;
  periods: { period: number; us: string[]; them: string[] }[]; // on court when each period starts
  events: PlayEvent[];
  length: number; // seconds of the whole game, overtime included
};

// Proposed: POST /season/{team_id}/games/{game_id}/horizon. The next games planned together: one
// minute budget per player across them, back-to-back limits, and a win goal.
export type HorizonRequest = { games: number; target: number; locks: Locks; profile: Profile; max_rotation: number };

export type HorizonGame = {
  game_id: string;
  date: string;
  opponent_id: string;
  home: boolean;
  back_to_back: boolean; // played the day after the game before it
  win_chance: number; // the win model as of the next game, before any plan
  weight: number; // 4p(1-p) + 0.5: a close game weighs more (the "weighted" rule)
  swing: number; // P(goal | win this game) - P(goal | lose it), with the recommended plan
};

export type HorizonStrategy = {
  name: "goal_search" | "weighted" | "game_by_game"; // the best split found for the goal, or one of the 2 simple rules
  games: { game_id: string; win_probability: number; minutes: { player_id: string; minutes: number }[]; resting: string[] }[];
  expected_wins: number;
  target_probability: number; // chance of at least `target` wins, with one shared shift of team strength
  independent_probability: number; // the same with the games taken as independent
  shares: number[] | null; // minutes of each budget each game may use; null: no split (game by game)
};

export type HorizonPlan = {
  games: HorizonGame[];
  players: { player_id: string; name: string; load_managed: string | null }[]; // why he is load managed
  budget: number; // minutes per player over the horizon
  back_to_back_budget: number; // minutes per player over the 2 nights of a back-to-back
  target: number;
  strategies: HorizonStrategy[]; // the search result first, then the 2 rules
  best: number;
  searched: number; // splits tried by the search
  sigma: number; // the shared shift of team strength, log odds
};
