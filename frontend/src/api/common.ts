// Small types and constants shared by several algorithms. They belong to no single algorithm.

export const MY_TEAM_ID = "1610612738"; // the Boston Celtics, the team of the app
export const SEASON = 2025; // the start year of the replay season

export type Algorithm = "linear_regression" | "ridge";
export type Lock = "out" | "starter";
export type Locks = Record<string, Lock>;
export type ProfileName = "scoring" | "rebounding" | "balanced" | "playmaking";
export type Weights = { points: number; rebounds: number; assists: number };
export type Profile = ProfileName | Weights;
export type StatLine = { points: number; rebounds: number; assists: number };
export type Range = { value: number; low: number; high: number };
export type Stat = "points" | "rebounds" | "assists";

// The evidence of a model version for one target, shared by linear regression (Models, Game result)
// and ridge (Models, Minutes and Player stats). It comes inside ModelVersion.
export type Evidence = {
  target: string;
  baselines: { name: string; mae: number; gap_interval: [number, number] }[];
  algorithms: { algorithm: Algorithm; fold_a: number; fold_b: number; mean: number }[];
  ablation: { group: string; score: number }[];
  coefficients: { feature: string; value: number }[];
  leakage: { test: string; passed: boolean; detail: string }[];
  residuals: { predicted: number; residual: number }[];
  forward: {
    season: number;
    rows: number;
    mae: number;
    winner_right: number | null; // only for the home margin
    baselines: { name: string; mae: number; gap_interval: [number, number] }[];
  } | null; // the season after the test season; null when the data has none
  outcome: {
    calibration: { bins: { predicted: number; observed: number; n: number }[]; ece: number };
    confusion: [[number, number], [number, number]];
    roc: [number, number][];
  } | null; // only for the home margin, which gives a win chance
};
