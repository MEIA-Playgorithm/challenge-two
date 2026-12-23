// Genetic algorithm (GA): the game plan. Input: the ridge predictions, the locks and the weights.
// Output: the starters and the minutes.
import type { Locks, Profile } from "../common";

// GA. Page: Plan (Strategy, Rotation).
export type PlanRequest = {
  locks: Locks;
  profile: Profile;
  rho: number;
  seeds: 1 | 10;
  availability_threshold: number;
  max_rotation?: number;
  caps?: Record<string, number>; // most minutes per player, from the 3-game plan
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
};

// GA: the starters, the minutes and the value of the plan. Pages: Plan (Rotation, Substitutions), court.
export type GamePlan = {
  starters: { player_id: string; slot: string }[];
  minutes: { player_id: string; minutes: number }[];
  objective: number;
  feasible: boolean;
  seconds: number;
  history: number[];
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

// GA: the plan with its checks. Pages: Plan (Rotation, Why this plan), Trades.
export type PlanResult = {
  lock_error: string | null;
  players: PlanPlayer[];
  plan: GamePlan | null;
  limits: PlanLimits;
  seeds: { mean: number; spread: number; feasible_share: number } | null; // 10 GA runs with seeds 42 to 51
  contingencies: { player_id: string; plan: GamePlan; value_change: number }[];
  rule_plans: { name: string; objective: number }[];
  model_versions: Record<string, number>; // the ridge model versions the plan read
  // The genetic algorithm run (the decisions service, seed 42) and the greedy check. The plan is the better one.
  ga: { objective: number; feasible: boolean; seconds: number; first_feasible: number | null; settings: Record<string, number> } | null;
  greedy_value: number | null;
  solver: "ga" | "greedy" | null;
};

// GA. Page: Trades.
export type TradeRequest = { team_id: string; game_id: string; out: string[]; in: string[]; profile: Profile };

// GA: the plan before and after a trade. Page: Trades.
export type TradeResult = { before: PlanResult; after: PlanResult; value_change: number };

// Proposed: POST /season/{team_id}/games/{game_id}/horizon. The next games planned together: one
// minute budget per player across them, back-to-back limits, and a win goal.
// GA. Page: Plan (Next games).
export type HorizonRequest = { games: number; target: number; locks: Locks; profile: Profile; max_rotation: number };

// GA: one of the next games. The win_chance and the swing come from linear regression. Page: Plan (Next games).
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

// GA: a split of the minutes over the next games. Page: Plan (Next games).
export type HorizonStrategy = {
  name: "goal_search" | "weighted" | "game_by_game"; // the best split found for the goal, or one of the 2 simple rules
  games: { game_id: string; win_probability: number; minutes: { player_id: string; minutes: number }[]; resting: string[] }[];
  expected_wins: number;
  target_probability: number; // chance of at least `target` wins, with one shared shift of team strength
  independent_probability: number; // the same with the games taken as independent
  shares: number[] | null; // minutes of each budget each game may use; null: no split (game by game)
};

// GA: the plan of the next games. Page: Plan (Next games).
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
