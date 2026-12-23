// Small types shared by several algorithms. They belong to no single algorithm.

export type Algorithm = "linear_regression" | "ridge";
export type Lock = "out" | "starter";
export type Locks = Record<string, Lock>;
export type ProfileName = "scoring" | "rebounding" | "balanced" | "playmaking";
export type Weights = { points: number; rebounds: number; assists: number };
export type Profile = ProfileName | Weights;
export type StatLine = { points: number; rebounds: number; assists: number };
export type Range = { value: number; low: number; high: number };
export type Stat = "points" | "rebounds" | "assists";

// Model evidence, shared by linear regression (Models, Game result) and ridge (Models, Minutes and Player stats).
// Route: GET /training/models/{name}/evidence (served by linear-regression/routes.ts).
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
