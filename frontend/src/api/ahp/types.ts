// AHP: the coach priorities.
import type { Locks, Profile, Stat, Weights } from "../common";
import type { PlanScore } from "../linear-regression/types";

// AHP: pair comparisons. Page: Plan (Strategy).
export type AhpRequest = { pairs: { a: Stat; b: Stat; value: number }[] };

// AHP: the weights of points, rebounds and assists. Pages: Plan (Strategy, Matchup).
export type Priorities = { name: string; weights: Weights; cr: number; consistent: boolean };

// AHP: a need of the game and its judgment. Part of GameRead. Page: Plan (Matchup).
export type GameReason = { need: Stat; title: string; detail: string; judgment: number };

// AHP: the goals of the coach. Page: Plan (Strategy).
export type Goal = "win" | "rest" | "young";

// AHP: the step from the worst to the best plan in goal a is value times as important as the same step in b. Page: Plan (Strategy).
export type GoalsRequest = { pairs: { a: Goal; b: Goal; value: number }[]; locks: Locks; profile: Profile };

// AHP: what a plan gives in each goal. The win chance comes from linear regression. Page: Plan (Strategy).
export type GoalMeasures = { win: number; key_minutes: number; young_minutes: number };

// AHP: the plans of the genetic algorithm, from the best to the worst for the coach. Page: Plan (Strategy).
export type GoalsResult = {
  weights: Record<Goal, number>;
  cr: number;
  consistent: boolean;
  key_players: string[]; // the 5 with the most predicted minutes
  young_players: string[]; // at most 23 years old
  worst: GoalMeasures;
  best: GoalMeasures;
  plans: { name: string; score: PlanScore; measures: GoalMeasures; points: number; beaten_by: string | null }[];
};
