// The names of the candidates, the features and the targets of the model comparisons, for the Models page.
import { season } from "./format";

export const MODEL_LABEL: Record<string, string> = {
  game_result: "Game result",
  player_performance: "Player stats",
  starting_fives: "Starting fives",
  game_win: "Who wins",
  player_production: "Player comparison",
};

const CANDIDATE: Record<string, string> = {
  "logistic_C0.1": "Logistic regression, C = 0.1",
  logistic_C1: "Logistic regression, C = 1",
  logistic_C10: "Logistic regression, C = 10",
  random_forest: "Random forest",
  gradient_boosting_l2_1: "Gradient boosting, L2 = 1",
  gradient_boosting_l2_10: "Gradient boosting, L2 = 10",
  elo: "Elo rating alone",
  home_frequency: "Always the home win share",
  ridge_1: "Ridge, penalty 1",
  ridge_100: "Ridge, penalty 100",
  forest: "Random forest",
  last10_mean: "Mean of the last 10 games",
  players_10: "Players, penalty 10",
  players_100: "Players, penalty 100",
  players_1000: "Players, penalty 1,000",
  players_fives_10: "Players and whole fives, penalty 10",
  players_fives_100: "Players and whole fives, penalty 100",
  players_fives_1000: "Players and whole fives, penalty 1,000",
  home_mean: "Always the mean home margin",
};
export const candidateName = (name: string) => CANDIDATE[name] ?? name;

export const TARGET_NAME: Record<string, string> = { points: "Points", rebounds_total: "Rebounds", assists: "Assists", minutes: "Minutes" };

const WINDOW: Record<string, string> = { last5: "last 5 games", last10: "last 10 games", season: "this season" };
const METRIC: Record<string, string> = {
  win: "Win share",
  points_for: "Points scored",
  points_against: "Points allowed",
  margin: "Margin",
  assists: "Assists",
  rebounds: "Rebounds",
  turnovers: "Turnovers",
  fg_percentage: "Shooting %",
  three_percentage: "3-point %",
  ft_percentage: "Free throw %",
  effective_fg_percentage: "Effective shooting %",
  offensive_rating: "Offensive rating",
  defensive_rating: "Defensive rating",
};

// "diff_last5_win" is "Win share, last 5 games". A name with no rule keeps its column.
export function featureName(feature: string): string {
  if (feature === "diff_elo") return "Elo rating";
  const [, window, metric] = /^diff_(last5|last10|season)_(.+)$/.exec(feature) ?? [];
  if (window && metric && METRIC[metric]) return `${METRIC[metric]}, ${WINDOW[window]}`;
  const words = feature.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

const count = (n: number | undefined) => (n ?? 0).toLocaleString("en");

// How the seasons split the rows of a comparison.
export const splitText = (m: { rows: Record<string, number>; first_season: number; validation_season: number; test_season: number }) =>
  `Trained on ${season(m.first_season)} to ${season(m.validation_season - 1)} (${count(m.rows.train)} rows), chosen on ${season(m.validation_season)} (${count(m.rows.validation)}) and tested once on ${season(m.test_season)} (${count(m.rows.test)}).`;
