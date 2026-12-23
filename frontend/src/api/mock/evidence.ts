// Invented model evidence and player roles. Anchored to the numbers in docs/SPEC_V2.md where it gives them
// (targets, today's scores, the forward holdout run), and kept consistent with each other.
import type { Evidence, PlayerRoles } from "../index";
import { DEMO_GAME_ID, PLAYERS, gameById } from "./facts";
import { gamePlayers, predictPlayer, roleOf } from "./predict";
import { mulberry32, normal } from "./rng";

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
      { name: "Average home margin", metrics: { mae_home_margin: 11.42 }, gap_interval: [-1.55, -1.19] },
      { name: "Elo", metrics: { mae_home_margin: 10.31 }, gap_interval: [-0.39, -0.13] },
      { name: "Random forest (tuned)", metrics: { mae_home_margin: 10.09 }, gap_interval: [-0.11, 0.03] },
      { name: "Gradient boosting (tuned)", metrics: { mae_home_margin: 10.07 }, gap_interval: [-0.09, 0.05] },
    ],
    tuning: [
      { parameters: { feature_set: "A" }, fold_a: 10.62, fold_b: 10.54, mean: 10.58 },
      { parameters: { feature_set: "B" }, fold_a: 10.24, fold_b: 10.16, mean: 10.2 },
      { parameters: { feature_set: "C" }, fold_a: 10.05, fold_b: 9.97, mean: 10.01 },
    ],
    calibration: calibration(7, 1230, -0.06),
    curves: {
      confusion: [[340, 205], [205, 480]],
      roc: rocPoints(0.714),
      pr: Array.from({ length: 11 }, (_, i) => [i / 10, Math.round((0.86 - 0.3 * (i / 10) ** 1.6) * 1000) / 1000] as [number, number]),
    },
    residuals: null,
    leakage: leakage([{ test: "Random split against season split", passed: true, detail: "Random split margin MAE 9.71, season split 9.97: the random split flatters the model" }]),
    ablation: [
      { group: "All 38 features (Set C)", score: 9.97 },
      { group: "Without margin ratings", score: 10.71 },
      { group: "Without score history", score: 10.22 },
      { group: "Without players Out", score: 10.09 },
      { group: "Without report flags", score: 9.99 },
    ],
    coefficients: [
      { feature: "margin_rating_team", value: 0.46 },
      { feature: "margin_rating_opponent", value: -0.46 },
      { feature: "missing_production_team", value: -17 },
      { feature: "missing_production_opponent", value: 17 },
      { feature: "home", value: 2.1 },
      { feature: "rest_difference", value: 0.42 },
    ],
    forward: { metrics: { mae_home_margin: 9.89, accuracy: 0.694, mae_gap_to_elo_low: -0.38, mae_gap_to_elo_high: 0.06 }, games: 160, frozen: { features: "Set C" } },
  },
  player_minutes: {
    model: "player_minutes",
    baselines: [
      { name: "Last 10 games mean", metrics: { mae_minutes: 5.04 }, gap_interval: [-0.63, -0.47] },
      { name: "Season mean", metrics: { mae_minutes: 5.61 }, gap_interval: [-1.21, -1.02] },
      { name: "Random forest (tuned)", metrics: { mae_minutes: 4.53 }, gap_interval: [-0.08, 0.01] },
      { name: "Gradient boosting (tuned)", metrics: { mae_minutes: 4.5 }, gap_interval: [-0.05, 0.03] },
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

