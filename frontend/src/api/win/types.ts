// Binary classification metrics and evidence. Page: Models, Who wins.
export type WinMetrics = { accuracy: number; log_loss: number; brier_score: number; roc_auc: number };
export type WinEvidence = {
  selected: string;
  selection_metric: string;
  candidates: { name: string; validation: WinMetrics; test: WinMetrics }[];
  baselines: { validation: Record<string, WinMetrics>; test: Record<string, WinMetrics> };
  validation_importance: { feature: string; mean_log_loss_increase: number; std: number; repeats: number }[];
  outcome: { calibration: { bins: { predicted: number; observed: number; n: number }[]; ece: number }; roc: [number, number][]; confusion: number[][] };
};
export type WinModelVersion = { name: string; version: number; rows: Record<string, number>; first_season: number; validation_season: number; test_season: number; features: string[]; evidence: { target: string; classification: WinEvidence }[] };
