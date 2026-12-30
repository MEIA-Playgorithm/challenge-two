// Binary classification metrics and evidence. Page: Models, Who wins.
// The positive class is a home win. A version from before 31 December 2026 has no precision, recall and f1.
export type WinMetrics = { accuracy: number; precision?: number; recall?: number; f1?: number; log_loss: number; brier_score: number; roc_auc: number };
export type WinEvidence = {
  selected: string;
  selection_metric: string;
  // The seasons that chose the method. validation is the mean of these seasons, and log_loss_std is their spread.
  selection_seasons?: number[];
  candidates: { name: string; validation: WinMetrics; test: WinMetrics; log_loss_std?: number }[];
  baselines: { validation: Record<string, WinMetrics>; test: Record<string, WinMetrics> };
  validation_importance: { feature: string; mean_log_loss_increase: number; std: number; repeats: number }[];
  outcome: { calibration: { bins: { predicted: number; observed: number; n: number }[]; ece: number }; roc: [number, number][]; confusion: number[][] };
};
export type WinModelVersion = { name: string; version: number; rows: Record<string, number>; first_season: number; validation_season: number; test_season: number; features: string[]; evidence: { target: string; classification: WinEvidence }[] };
