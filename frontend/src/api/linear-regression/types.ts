// Linear regression: game outcome. Input: team features and the planned minutes. Output: win chance.
import type { Algorithm, Locks, Profile } from "../common";
import type { PlanResult } from "../genetic-algorithm/types";

// Linear regression: the push of one feature on the predicted margin of the team, in points. Pages: Predict, Plan (Matchup).
export type Driver = { feature: string; label: string; points: number };

// Linear regression: the win chance before any plan. The model predicts the margin (team minus opponent, in points);
// the win chance is the chance that a normal margin with this mean and sigma is above 0.
// intercept plus the points of the drivers is the margin. Pages: Predict, Plan (Matchup).
export type WinChance = {
  game_id: string;
  home: boolean;
  win_probability: number;
  margin: number;
  sigma: number; // the spread of the validation errors of the margin, in points
  algorithm: Algorithm;
  model_version: number;
  cutoff: string;
  drivers: Driver[]; // the 5 largest pushes
  intercept: number; // the home edge and the features that are not in the drivers, in points
};

// Linear regression: the outcome part of one game of the prediction errors. Page: Season (Prediction errors).
export type OutcomeErrors = {
  win_chance: number;
  won: boolean;
  correct: boolean;
  log_loss: number;
  brier: number;
};

// Linear regression, then a season simulation on the win chances. Page: Season (Expected wins).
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

// Proposed: POST /season/{team_id}/games/{game_id}/plan/win-chance. The coach's own plan, scored by the
// same win model and the same matchup needs as the model plan.
// Linear regression. Page: Plan (header, plan list).
export type PlanScoreRequest = { locks: Locks; profile: Profile; max_rotation: number; caps?: Record<string, number> };

// Linear regression: the win chance of a plan. The plan itself (result) comes from the genetic algorithm.
// Page: Plan (header, plan list).
export type PlanScore = {
  request: PlanScoreRequest;
  result: PlanResult;
  fit: number; // plan value under the matchup weights, against the balanced plan (0.03 = 3% more)
  plan_log_odds: number; // the push of this plan on the win chance
  win_probability: number | null; // null when there is no plan
};
