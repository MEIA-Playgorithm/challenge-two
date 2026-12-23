// The model versions of the mock, kept in memory: a reload brings back version 1 of each model.
// The scores are invented, like the rest of the model evidence.
import type { Algorithm, ModelVersion } from "../index";

function firstVersion(
  name: string,
  data: string,
  algorithm: Algorithm,
  features: string[],
  targets: string[],
  rows: ModelVersion["rows"],
  scores: Pick<ModelVersion, "validation" | "test" | "residual_std">,
): ModelVersion {
  // The app shows no coefficient of a version, so the mock model holds zeros.
  const zeros = features.map(() => 0);
  return {
    name,
    version: 1,
    created_at: "2026-02-01T10:00:00Z",
    active: true,
    data,
    algorithm,
    features,
    targets,
    first_season: 2019,
    validation_season: 2024,
    test_season: 2025,
    rows,
    ...scores,
    model: { algorithm, features, targets, feature_means: zeros, intercepts: targets.map(() => 0), coefficients: targets.map(() => zeros) },
  };
}

const PLAYER_ROWS = { train: 118_502, validation: 25_118, final: 143_620, test: 25_402 };

let versions: ModelVersion[] = [
  firstVersion(
    "game_result",
    "game_features",
    "linear_regression",
    [
      "home", "margin_rating_team", "margin_rating_opponent", "elo_difference", "rest_days_team", "rest_days_opponent",
      "back_to_back_team", "back_to_back_opponent", "win_share_last_10_team", "win_share_last_10_opponent",
      "points_for_last_10_team", "points_against_last_10_team", "players_out_team", "players_out_opponent",
      "missing_production_team", "missing_production_opponent", "report_flag_team", "report_flag_opponent",
    ],
    ["home_margin"],
    { train: 5829, validation: 1226, final: 7055, test: 1230 },
    {
      validation: { mae_home_margin: 9.97, rmse_home_margin: 12.5, r2_home_margin: 0.19, mean_mae: 9.97 },
      test: { mae_home_margin: 10.05, rmse_home_margin: 12.61, r2_home_margin: 0.18, mean_mae: 10.05 },
      residual_std: { home_margin: 12.5 },
    },
  ),
  firstVersion(
    "player_minutes",
    "player_features",
    "ridge",
    ["minutes_last_10", "minutes_season", "starts_last_10", "days_since_last_game", "teammates_out_minutes", "games_with_team"],
    ["minutes"],
    PLAYER_ROWS,
    {
      validation: { mae_minutes: 4.46, rmse_minutes: 6.02, r2_minutes: 0.69, mean_mae: 4.46 },
      test: { mae_minutes: 4.49, rmse_minutes: 6.08, r2_minutes: 0.68, mean_mae: 4.49 },
      residual_std: { minutes: 6.02 },
    },
  ),
  firstVersion(
    "player_performance",
    "player_features",
    "ridge",
    [
      "points_weighted", "rebounds_weighted", "assists_weighted", "points_previous_season", "minutes_predicted",
      "opponent_points_allowed", "opponent_rebounds_allowed", "teammates_out_production", "home",
    ],
    ["points", "rebounds_total", "assists"],
    PLAYER_ROWS,
    {
      validation: { mae_points: 4.5, mae_rebounds_total: 1.92, mae_assists: 1.37, rmse_points: 5.9, rmse_rebounds_total: 2.5, rmse_assists: 1.8, r2_points: 0.55, r2_rebounds_total: 0.5, r2_assists: 0.52, mean_mae: 2.6 },
      test: { mae_points: 4.52, mae_rebounds_total: 1.94, mae_assists: 1.39, rmse_points: 5.93, rmse_rebounds_total: 2.52, rmse_assists: 1.82, r2_points: 0.54, r2_rebounds_total: 0.49, r2_assists: 0.51, mean_mae: 2.62 },
      residual_std: { points: 5.9, rebounds_total: 2.5, assists: 1.8 },
    },
  ),
];

// All versions of a model, newest first.
export function modelVersions(name: string): ModelVersion[] {
  return versions.filter((v) => v.name === name).sort((a, b) => b.version - a.version);
}

export const activeModels = () => versions.filter((v) => v.active);

export function activeVersion(name: string): ModelVersion {
  const found = versions.find((v) => v.name === name && v.active);
  if (!found) throw { status: 404, detail: `Model ${name} is not trained.` };
  return found;
}

// The versions of the 2 player models, as the players and the plan answers report them.
export const playerVersions = () => ({
  player_performance: activeVersion("player_performance").version,
  player_minutes: activeVersion("player_minutes").version,
});

// Training again on the same data gives the same linear model, so the new version keeps the scores.
export function trainVersion(name: string): ModelVersion {
  const latest = modelVersions(name)[0];
  if (!latest) throw { status: 422, detail: `The prototype cannot train ${name}.` };
  const trained = { ...latest, version: latest.version + 1, created_at: new Date().toISOString(), active: false };
  versions = [...versions, trained];
  return trained;
}

export function activateVersion(name: string, version: number): ModelVersion {
  if (!versions.some((v) => v.name === name && v.version === version)) {
    throw { status: 404, detail: `Model ${name} has no version ${version}.` };
  }
  versions = versions.map((v) => (v.name === name ? { ...v, active: v.version === version } : v));
  return activeVersion(name);
}
