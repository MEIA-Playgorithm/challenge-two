// AHP: the coach priorities. Static mock data. TODO: check if TOPSIS ranks the priorities better.
import type { Stat, Weights } from "../common";

// AHP: pair comparisons. Page: Plan (Strategy).
export type AhpRequest = { pairs: { a: Stat; b: Stat; value: number }[] };

// AHP: the weights of points, rebounds and assists. Pages: Plan (Strategy, Matchup).
export type Priorities = { name: string; weights: Weights; cr: number; consistent: boolean };

// AHP: a need of the game and its judgment. Part of GameRead. Page: Plan (Matchup).
export type GameReason = { need: Stat; title: string; detail: string; judgment: number };
