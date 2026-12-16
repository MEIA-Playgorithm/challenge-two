// Invented model summaries and evidence. Anchored to the numbers in docs/SPEC_V2.md where it gives them
// (targets, today's scores, the forward holdout run), and kept consistent with each other.
import type { Evidence, ModelSummary, PlayerRoles } from "../index";
import { DEMO_GAME_ID, PLAYERS, gameById } from "./facts";
import { gamePlayers, predictPlayer, roleOf } from "./predict";
import { mulberry32, normal } from "./rng";

const split = { column: "season_start", validation: 2024, test: 2025 };

export const MODELS: ModelSummary[] = [
  {
    name: "game_result",
    table: "game_features",
    features: [
      "home", "margin_rating_team", "margin_rating_opponent", "elo_difference", "rest_days_team", "rest_days_opponent",
      "back_to_back_team", "back_to_back_opponent", "win_share_last_10_team", "win_share_last_10_opponent",
      "points_for_last_10_team", "points_against_last_10_team", "players_out_team", "players_out_opponent",
      "missing_production_team", "missing_production_opponent", "report_flag_team", "report_flag_opponent",
    ],
    target: ["home_win"],
    technique: "Logistic regression",
    parameters: { C: 0.1, half_life_days: 730, imputer: "median", missing_flags: true },
    task: "classification",
    split,
    rows: { train: 5829, validation: 1226, test: 1230 },
    validation: { log_loss: 0.5932, accuracy: 0.672, brier: 0.2041, auc: 0.731 },
    test: { log_loss: 0.6044, accuracy: 0.667, brier: 0.2092, auc: 0.714 },
  },
  {
    name: "availability",
    table: "player_availability_features",
    features: [
      "played_share_last_10", "days_since_last_game", "games_with_team", "status_out", "status_doubtful",
      "status_questionable", "status_probable", "on_report", "minutes_last_5", "back_to_back", "age",
    ],
    target: ["played"],
    technique: "Logistic regression",
    parameters: { C: 0.3, imputer: "median" },
    task: "classification",
    split,
    rows: { train: 152_340, validation: 31_884, test: 32_106 },
    validation: { log_loss: 0.2386, accuracy: 0.903, brier: 0.0724, auc: 0.944 },
    test: { log_loss: 0.2431, accuracy: 0.899, brier: 0.0741, auc: 0.939 },
  },
  {
    name: "player_minutes",
    table: "player_features",
    features: ["minutes_last_10", "minutes_season", "starts_last_10", "days_since_last_game", "teammates_out_minutes", "games_with_team"],
    target: ["minutes"],
    technique: "Ridge regression",
    parameters: { alpha: 3.0 },
    task: "regression",
    split,
    rows: { train: 118_502, validation: 25_118, test: 25_402 },
    validation: { mae: 4.46, rmse: 6.02, coverage_80: 0.81 },
    test: { mae: 4.49, rmse: 6.08, coverage_80: 0.79 },
  },
  {
    name: "player_performance",
    table: "player_features",
    features: [
      "points_weighted", "rebounds_weighted", "assists_weighted", "points_previous_season", "minutes_predicted",
      "opponent_points_allowed", "opponent_rebounds_allowed", "teammates_out_production", "home",
    ],
    target: ["points", "rebounds", "assists"],
    technique: "Ridge regression",
    parameters: { alpha: 1.0, per_target: true },
    task: "regression",
    split,
    rows: { train: 118_502, validation: 25_118, test: 25_402 },
    validation: { mae_points: 4.5, mae_rebounds: 1.92, mae_assists: 1.37, coverage_80: 0.8 },
    test: { mae_points: 4.52, mae_rebounds: 1.94, mae_assists: 1.39, coverage_80: 0.78 },
  },
];

function rocPoints(auc: number): [number, number][] {
  // Binormal curve with the given AUC (equal variance).
  const d = Math.SQRT2 * inverseNormal(auc);
  return Array.from({ length: 21 }, (_, i) => {
    const fpr = i / 20;
    const t = inverseNormal(1 - Math.min(Math.max(fpr, 1e-4), 1 - 1e-4));
    return [fpr, i === 0 ? 0 : i === 20 ? 1 : 1 - cdf(t - d)] as [number, number];
  });
}

function cdf(x: number) {
  return 0.5 * (1 + erf(x / Math.SQRT2));
}

function erf(x: number) {
  const t = 1 / (1 + 0.3275911 * Math.abs(x));
  const y = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
  return x >= 0 ? y : -y;
}

function inverseNormal(p: number) {
  let lo = -8;
  let hi = 8;
  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2;
    if (cdf(mid) < p) lo = mid;
    else hi = mid;
  }
  return (lo + hi) / 2;
}

function calibration(seed: number, n: number, skew: number) {
  const rand = mulberry32(seed);
  const bins = Array.from({ length: 10 }, (_, i) => {
    const predicted = 0.05 + i * 0.1;
    const observed = Math.min(0.99, Math.max(0.01, predicted + skew * (predicted - 0.5) + 0.03 * normal(rand)));
    return { predicted, observed: Math.round(observed * 1000) / 1000, n: Math.round(n * (0.04 + 0.16 * Math.exp(-((predicted - 0.6) ** 2) / 0.08))) };
  });
  const total = bins.reduce((a, b) => a + b.n, 0);
  const ece = bins.reduce((a, b) => a + (b.n / total) * Math.abs(b.observed - b.predicted), 0);
  return { bins, ece: Math.round(ece * 1000) / 1000 };
}

function residuals(seed: number, scale: number, center: number) {
  const rand = mulberry32(seed);
  return Array.from({ length: 160 }, (_, i) => {
    const predicted = Math.max(0, center + center * 0.6 * normal(rand));
    const d = new Date(Date.UTC(2025, 9, 22 + Math.floor(i * 1.05)));
    return { predicted: Math.round(predicted * 10) / 10, residual: Math.round(scale * normal(rand) * (0.6 + predicted / (center * 2)) * 10) / 10, date: d.toISOString().slice(0, 10) };
  });
}

const leakage = (extra: { test: string; passed: boolean; detail: string }[] = []) => [
  { test: "Delete results of game day and later, recompute features", passed: true, detail: "0 of 38 columns changed on 1,230 test games" },
  { test: "Delete injury reports after the cutoff, recompute features", passed: true, detail: "0 rows changed. Cutoff 00:00 US Eastern of game day." },
  { test: "Shuffled target", passed: true, detail: "AUC 0.503 over 20 shuffles (expected near 0.5)" },
  { test: "Imputer and scaler fit on training rows only", passed: true, detail: "Refit inside each tuning fold" },
  ...extra,
];

export const EVIDENCE: Record<string, Evidence> = {
  game_result: {
    model: "game_result",
    baselines: [
      { name: "Home win rate", metrics: { log_loss: 0.6842, accuracy: 0.551, brier: 0.2455 }, gap_interval: [-0.098, -0.063] },
      { name: "Elo", metrics: { log_loss: 0.6268, accuracy: 0.648, brier: 0.2189 }, gap_interval: [-0.041, -0.003] },
      { name: "Random forest (tuned)", metrics: { log_loss: 0.6081, accuracy: 0.661, brier: 0.2103 }, gap_interval: [-0.012, 0.004] },
      { name: "Gradient boosting (tuned)", metrics: { log_loss: 0.6062, accuracy: 0.664, brier: 0.2098 }, gap_interval: [-0.010, 0.006] },
    ],
    tuning: [0.01, 0.03, 0.1, 0.3, 1].flatMap((C) =>
      [365, 730].map((h) => {
        const a = 0.6 + 0.012 * Math.abs(Math.log10(C) + 1) + (h === 365 ? 0.004 : 0);
        const b = a - 0.007 + 0.001 * Math.log10(C);
        return { parameters: { C, half_life_days: h }, fold_a: Math.round(a * 10000) / 10000, fold_b: Math.round(b * 10000) / 10000, mean: Math.round(((a + b) / 2) * 10000) / 10000 };
      }),
    ),
    calibration: calibration(7, 1230, -0.06),
    curves: {
      confusion: [[340, 205], [205, 480]],
      roc: rocPoints(0.714),
      pr: Array.from({ length: 11 }, (_, i) => [i / 10, Math.round((0.86 - 0.3 * (i / 10) ** 1.6) * 1000) / 1000] as [number, number]),
    },
    residuals: null,
    leakage: leakage([{ test: "Random split against season split", passed: true, detail: "Random split log loss 0.571, season split 0.593: the random split flatters the model" }]),
    ablation: [
      { group: "All 38 features (Set C)", score: 0.5932 },
      { group: "Without margin ratings", score: 0.638 },
      { group: "Without score history", score: 0.6105 },
      { group: "Without players Out", score: 0.6012 },
      { group: "Without report flags", score: 0.5961 },
    ],
    coefficients: [
      { feature: "margin_rating_team", value: 0.065 },
      { feature: "margin_rating_opponent", value: -0.065 },
      { feature: "missing_production_team", value: -2.4 },
      { feature: "missing_production_opponent", value: 2.4 },
      { feature: "home", value: 0.3 },
      { feature: "rest_difference", value: 0.06 },
    ],
    forward: { metrics: { log_loss: 0.581, accuracy: 0.694, log_loss_gap_to_elo_low: -0.024, log_loss_gap_to_elo_high: 0.006 }, games: 160, frozen: { features: "Set C", C: 0.1, half_life_days: 730 } },
  },
  availability: {
    model: "availability",
    baselines: [
      { name: "Base rate", metrics: { log_loss: 0.5204, accuracy: 0.781 }, gap_interval: [-0.291, -0.264] },
      { name: "Today's 9-feature model", metrics: { log_loss: 0.434, accuracy: 0.842 }, gap_interval: [-0.204, -0.178] },
      { name: "Random forest (tuned)", metrics: { log_loss: 0.2478, accuracy: 0.897 }, gap_interval: [-0.009, 0.0] },
      { name: "Gradient boosting (tuned)", metrics: { log_loss: 0.2455, accuracy: 0.898 }, gap_interval: [-0.006, 0.002] },
    ],
    tuning: [0.03, 0.1, 0.3, 1].map((C, i) => ({ parameters: { C }, fold_a: [0.2512, 0.2441, 0.2405, 0.2418][i]!, fold_b: [0.2478, 0.2409, 0.2372, 0.2389][i]!, mean: [0.2495, 0.2425, 0.2389, 0.2404][i]! })),
    calibration: calibration(11, 32106, 0.02),
    curves: { confusion: [[5410, 1622], [1620, 23454]], roc: rocPoints(0.939), pr: Array.from({ length: 11 }, (_, i) => [i / 10, Math.round((0.99 - 0.2 * (i / 10) ** 3) * 1000) / 1000] as [number, number]) },
    residuals: null,
    leakage: leakage([{ test: "Report read up to 90 minutes before tip", passed: true, detail: "No report after the cutoff reached a feature" }]),
    ablation: [
      { group: "All features", score: 0.2431 },
      { group: "Without injury status", score: 0.4102 },
      { group: "Without team game history", score: 0.2694 },
      { group: "Without rest", score: 0.2459 },
    ],
    coefficients: [
      { feature: "status_out", value: -4.1 },
      { feature: "status_doubtful", value: -2.2 },
      { feature: "played_share_last_10", value: 2.6 },
      { feature: "status_questionable", value: -0.9 },
      { feature: "games_with_team", value: 0.3 },
    ],
    forward: null,
  },
  player_minutes: {
    model: "player_minutes",
    baselines: [
      { name: "Last 10 games mean", metrics: { mae: 5.04 }, gap_interval: [-0.63, -0.47] },
      { name: "Season mean", metrics: { mae: 5.61 }, gap_interval: [-1.21, -1.02] },
      { name: "Random forest (tuned)", metrics: { mae: 4.53 }, gap_interval: [-0.08, 0.01] },
      { name: "Gradient boosting (tuned)", metrics: { mae: 4.5 }, gap_interval: [-0.05, 0.03] },
    ],
    tuning: [0.3, 1, 3, 10].map((alpha, i) => ({ parameters: { alpha }, fold_a: [4.58, 4.52, 4.49, 4.51][i]!, fold_b: [4.51, 4.47, 4.44, 4.47][i]!, mean: [4.545, 4.495, 4.465, 4.49][i]! })),
    calibration: null,
    curves: null,
    residuals: residuals(5, 4.5, 22),
    leakage: leakage(),
    ablation: [
      { group: "All features", score: 4.49 },
      { group: "Without recent minutes", score: 6.12 },
      { group: "Without teammates Out", score: 4.71 },
      { group: "Without starts", score: 4.58 },
    ],
    coefficients: [
      { feature: "minutes_last_10", value: 0.62 },
      { feature: "minutes_season", value: 0.24 },
      { feature: "teammates_out_minutes", value: 0.08 },
      { feature: "starts_last_10", value: 0.41 },
    ],
    forward: null,
  },
  player_performance: {
    model: "player_performance",
    baselines: [
      { name: "Last 10 average", metrics: { mae_points: 4.67, mae_rebounds: 2.01, mae_assists: 1.43 }, gap_interval: [-0.21, -0.09] },
      { name: "Today's 17-feature model", metrics: { mae_points: 4.54, mae_rebounds: 1.95, mae_assists: 1.4 }, gap_interval: [-0.05, 0.01] },
      { name: "Random forest (tuned)", metrics: { mae_points: 4.58, mae_rebounds: 1.97, mae_assists: 1.41 }, gap_interval: [-0.09, -0.01] },
      { name: "Gradient boosting (tuned)", metrics: { mae_points: 4.55, mae_rebounds: 1.95, mae_assists: 1.4 }, gap_interval: [-0.06, 0.01] },
    ],
    tuning: [0.3, 1, 3].map((alpha, i) => ({ parameters: { alpha }, fold_a: [4.55, 4.52, 4.54][i]!, fold_b: [4.5, 4.48, 4.49][i]!, mean: [4.525, 4.5, 4.515][i]! })),
    calibration: null,
    curves: null,
    residuals: residuals(9, 4.4, 12),
    leakage: leakage(),
    ablation: [
      { group: "All features", score: 4.52 },
      { group: "Without weighted history", score: 5.31 },
      { group: "Without previous season", score: 4.6 },
      { group: "Without opponent", score: 4.55 },
    ],
    coefficients: [
      { feature: "points_weighted", value: 0.71 },
      { feature: "minutes_predicted", value: 0.18 },
      { feature: "points_previous_season", value: 0.12 },
      { feature: "opponent_points_allowed", value: 0.05 },
    ],
    forward: null,
  },
};

// Player roles: per 36 minute rates of the players in the prototype data, placed on two fixed axes.
// shortcut: rules instead of K-means and fixed axes instead of PCA, the real R1 fits both on training seasons.
export function playerRoles(): PlayerRoles {
  const game = gameById(DEMO_GAME_ID)!;
  const rows = Object.values(PLAYERS)
    .map((p) => {
      const pred = predictPlayer(p, game.date);
      const role = roleOf(pred, p.position);
      if (!pred || !role || pred.minutes < 8) return null;
      const per36 = (x: number) => (x / pred.minutes) * 36;
      return { p, role, pts: per36(pred.points), reb: per36(pred.rebounds), ast: per36(pred.assists) };
    })
    .filter((r): r is NonNullable<typeof r> => r !== null);
  const z = (k: "pts" | "reb" | "ast") => {
    const xs = rows.map((r) => r[k]);
    const m = xs.reduce((a, b) => a + b, 0) / xs.length;
    const s = Math.sqrt(xs.reduce((a, b) => a + (b - m) ** 2, 0) / xs.length) || 1;
    return (x: number) => (x - m) / s;
  };
  const [zp, zr, za] = [z("pts"), z("reb"), z("ast")];
  const roles = ["Creator", "Scoring wing", "Connector", "Interior big"].map((role) => {
    const members = rows.filter((r) => r.role === role);
    const avg = (k: "pts" | "reb" | "ast") => Math.round((members.reduce((a, r) => a + r[k], 0) / Math.max(1, members.length)) * 10) / 10;
    return { role, centre: { points_per_36: avg("pts"), rebounds_per_36: avg("reb"), assists_per_36: avg("ast") } };
  });
  const bosIds = new Set(gamePlayers(game, "us").players.map((p) => p.player_id));
  return {
    roles,
    players: rows.map((r) => ({
      player_id: r.p.id,
      name: `${r.p.name}${bosIds.has(r.p.id) ? "" : " (MIA)"}`,
      role: r.role,
      x: Math.round(((zp(r.pts) + za(r.ast)) / Math.SQRT2) * 100) / 100,
      y: Math.round(((zr(r.reb) - za(r.ast)) / Math.SQRT2) * 100) / 100,
    })),
  };
}

