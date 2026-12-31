// The names of the candidates, the features and the targets of the model comparisons, for the Models page.
import { season } from "./format";

export const MODEL_LABEL: Record<string, string> = {
  game_result: "Game result",
  player_performance: "Player stats",
  starting_fives: "Starting fives",
  game_win: "Winner methods",
  player_production: "Player methods",
};

const CANDIDATE: Record<string, string> = {
  "logistic_C0.1": "Logistic regression, C = 0.1",
  logistic_C1: "Logistic regression, C = 1",
  logistic_C10: "Logistic regression, C = 10",
  "elastic_net_C0.03": "Elastic net, C = 0.03",
  "elastic_net_C0.1": "Elastic net, C = 0.1",
  decision_tree_depth_3: "Decision tree, 3 levels",
  decision_tree_depth_4: "Decision tree, 4 levels",
  random_forest: "Random forest",
  gradient_boosting_l2_1: "Gradient boosting, L2 = 1",
  gradient_boosting_l2_10: "Gradient boosting, L2 = 10",
  elo: "Team rating alone (Elo)",
  home_frequency: "Always the home team",
  ridge_1: "Ridge, penalty 1",
  ridge_100: "Ridge, penalty 100",
  forest: "Random forest",
  last10_mean: "Average of the last 10 games",
  decayed_mean: "Average that counts recent games more",
  players_10: "Players, penalty 10",
  players_100: "Players, penalty 100",
  players_1000: "Players, penalty 1,000",
  players_fives_10: "Players and whole fives, penalty 10",
  players_fives_100: "Players and whole fives, penalty 100",
  players_fives_1000: "Players and whole fives, penalty 1,000",
  home_mean: "Always the average home margin",
};
export const candidateName = (name: string) => CANDIDATE[name] ?? name;

// The simple rules that a model must beat, and the groups of inputs that a check takes out.
const BASELINE: Record<string, string> = {
  "Train average": "Average of the past seasons",
  "Season margin": "Margins so far this season",
  "Last 10 games": "Average of the last 10 games",
  "Recent form": "Average that counts recent games more",
};
export const baselineName = (name: string) => BASELINE[name] ?? name;

export const TARGET_NAME: Record<string, string> = { points: "Points", rebounds_total: "Rebounds", assists: "Assists", minutes: "Minutes" };

const WINDOW: Record<string, string> = { last5: "last 5 games", last10: "last 10 games", season: "this season" };
// The averages that count recent games more, by the number of games after which a game counts half.
const DECAY: Record<string, string> = { "3": "very recent games", "6": "recent games", "12": "usual level", "50": "long average" };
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

// The inputs with no rule in featureName.
const FEATURE: Record<string, string> = {
  diff_elo: "Team rating (Elo)",
  elo_probability: "Win chance from the team rating (Elo)",
  diff_plan: "Production of the usual rotation",
  diff_missing: "Production of missing players",
  diff_lineup_value: "Value of the players who can play",
  diff_impact: "Plus-minus of the squad, this season and last",
  diff_previous_win: "Win share, last season",
  diff_previous_margin: "Margin, last season",
  diff_opponent_adjusted_margin: "Margin, adjusted for the opponents",
  home_games_played: "Games played, home team",
  away_games_played: "Games played, away team",
  home_rest_days: "Rest days, home team",
  away_rest_days: "Rest days, away team",
  home_back_to_back: "Played the day before, home team",
  away_back_to_back: "Played the day before, away team",
  home: "Plays at home",
  history_count: "Earlier games this season",
  rest_days: "Rest days",
  last_minutes: "Minutes, last game",
  minutes_scale: "Minutes left by missing team mates",
};
const PLAYER_STAT: Record<string, string> = {
  ...TARGET_NAME,
  steals: "Steals",
  blocks: "Blocks",
  turnovers: "Turnovers",
  field_goals_attempted: "Shots taken",
};

// "diff_last5_win" is "Win share, last 5 games" and "points_last10" is "Points, last 10 games".
// A name with no rule keeps its column.
export function featureName(feature: string): string {
  if (FEATURE[feature]) return FEATURE[feature];
  const [, window, metric] = /^diff_(last5|last10|season)_(.+)$/.exec(feature) ?? [];
  if (window && metric && METRIC[metric]) return `${METRIC[metric]}, ${WINDOW[window]}`;
  const [, stat, last] = /^(.+)_(last5|last10)$/.exec(feature) ?? [];
  if (stat && last && PLAYER_STAT[stat]) return `${PLAYER_STAT[stat]}, ${WINDOW[last]}`;
  const [, decayed, games] = /^(.+)_decay(\d+)$/.exec(feature) ?? [];
  if (decayed && games && PLAYER_STAT[decayed]) return `${PLAYER_STAT[decayed]}, ${DECAY[games] ?? "earlier games"}`;
  const [, scaled] = /^(.+)_scaled$/.exec(feature) ?? [];
  if (scaled && PLAYER_STAT[scaled]) return `${PLAYER_STAT[scaled]}, for who can play tonight`;
  const words = feature.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

// Two errors closer than this share look the same to a coach. The exact gap stays in the detail.
const SAME = 0.03;
export const compareErrors = (model: number, other: number): "better" | "same" | "worse" =>
  Math.abs(model - other) <= other * SAME ? "same" : model < other ? "better" : "worse";

const count = (n: number | undefined) => (n ?? 0).toLocaleString("en");

// How the seasons split the rows of a comparison.
export const splitText = (m: { rows: Record<string, number>; first_season: number; validation_season: number; test_season: number }) =>
  `Trained on ${season(m.first_season)} to ${season(m.validation_season - 1)} (${count(m.rows.train)} rows), chosen on ${season(m.validation_season)} (${count(m.rows.validation)}) and tested once on ${season(m.test_season)} (${count(m.rows.test)}).`;
