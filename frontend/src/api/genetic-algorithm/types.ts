// Genetic algorithm (GA): the game plan. Input: the ridge predictions, the locks and the weights.
// Output: the starters and the minutes.
import type { Locks, Profile } from "../common";

// GA: the choices of the coach, sent to /plan, /plan/win-chance, /plan/checks and /substitutions.
// Page: Plan.
export type PlanRequest = {
  locks: Locks;
  profile: Profile;
  max_rotation: number;
  caps: Record<string, number>; // most minutes per player, from the next games plan; {} is none
};

// GA: one player as the plan reads him (the production comes from ridge). Page: Plan (Rotation).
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
  lineup_coefficient: number | null; // points of margin he adds to a starting five; null: unknown, the plan uses 0
  margin_value: number; // points that he moves the margin in 48 minutes; the win chance of the plan uses it
};

// GA: the starters, the minutes and the value of the plan. Pages: Plan (Rotation, Substitutions), court.
export type GamePlan = {
  starters: { player_id: string; slot: string }[];
  minutes: { player_id: string; minutes: number }[];
  objective: number;
  feasible: boolean;
  seconds: number;
  history: (number | null)[]; // the best plan score so far in each generation; null before the first valid plan
};

// GA: the limits of a plan. Page: Plan (Rotation).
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

// GA: the plan of one game. Pages: Plan (Rotation, Why this plan), Trades.
export type PlanResult = {
  lock_error: string | null;
  model_versions: Record<string, number>; // the ridge model versions the plan read
  players: PlanPlayer[];
  plan: GamePlan | null;
  limits: PlanLimits;
  rule_plans: { name: string; objective: number }[];
};

// GA: the checks of a plan: 10 runs.
// Page: Plan (Why this plan).
export type PlanChecks = {
  runs: { mean: number; spread: number; feasible_share: number };
};

// GA: plan B, the plan without each key player, from the largest loss to the smallest. Page: Plan (Rotation, Plan B).
export type AbsencePlans = {
  win_chance: number | null; // with the plan shown
  plans: {
    player_id: string;
    minutes: number;
    win_chance: number | null; // null: the other players have no plan
    cost: number | null;
    gains: { player_id: string; minutes: number }[];
    new_starters: string[];
  }[];
};

// GA. Page: Trades.
export type TradeRequest = { partner_id: string; send: string[]; receive: string[] };

// GA + linear regression: what a trade changes for 1 team, against the best it can do alone. Page: Trades.
export type TradeSide = {
  team_id: string;
  margin_change: number | null; // points in an average game; null: a plan does not exist
  games_left: number;
  wins_left: number; // expected wins in the games left, with no trade
  wins_change: number | null;
  bench_instead: boolean; // with no trade, it is better to bench the players it sends
  before: PlanResult;
  after: PlanResult;
  value_change: number | null; // plan score
};

// GA + linear regression: a trade judged for both teams. Page: Trades.
export type TradeResult = {
  verdict: "both_gain" | "only_you" | "no_gain" | "you_lose" | "no_plan";
  min_gain: number;
  ours: TradeSide;
  theirs: TradeSide;
};

// The trades that both teams can accept, the best first (Nash bargaining). Page: Trades.
export type TradeSearchRequest = { partner_id: string; untouchable: string[]; wanted: string[] };
export type FoundTrade = { send: string[]; receive: string[]; result: TradeResult };
export type TradeSearch = { trades: FoundTrade[]; swaps: number; promising: number; checked: number; min_gain: number; seconds: number };
