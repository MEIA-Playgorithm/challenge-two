// The names of the candidates, the features and the targets of the model comparisons, for the Models page.
import { season } from "./format";

export const MODEL_LABEL: Record<string, string> = {
  game_result: "Game result",
  player_performance: "Player stats",
  starting_fives: "Starting fives",
  game_win: "Other ways to pick a winner",
  player_production: "Other ways to predict a player",
};

const CANDIDATE: Record<string, string> = {
  played_share: "The same chance for everybody",
  status_table: "The injury report alone",
  "logistic_C0.1": "Logistic regression, C = 0.1",
  logistic_C1: "Logistic regression, C = 1",
  logistic_C10: "Logistic regression, C = 10",
  "elastic_net_C0.03": "Logistic regression with fewer inputs, C = 0.03",
  "elastic_net_C0.1": "Logistic regression with fewer inputs, C = 0.1",
  decision_tree_depth_3: "Decision tree, 3 questions deep",
  decision_tree_depth_4: "Decision tree, 4 questions deep",
  random_forest: "Random forest",
  gradient_boosting_l2_1: "Gradient boosting, L2 = 1",
  gradient_boosting_l2_10: "Gradient boosting, L2 = 10",
  gradient_boosting_depth_5: "Gradient boosting, 5 questions deep",
  elo: "Team rating alone (Elo)",
  home_frequency: "Always the home team",
  ridge_1: "Ridge, penalty 1",
  ridge_100: "Ridge, penalty 100",
  forest: "Random forest",
  last10_mean: "Average of the last 10 games",
  decayed_mean: "Average that counts the newest games more",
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
};
export const baselineName = (name: string) => BASELINE[name] ?? name;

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

// The inputs with no rule in featureName.
const FEATURE: Record<string, string> = {
  status_out: "Listed as Out",
  status_doubtful: "Listed as Doubtful",
  status_questionable: "Listed as Questionable",
  status_probable: "Listed as Probable",
  status_available: "Listed as Available",
  not_listed: "Not on the injury report",
  reason_illness: "Reason: illness",
  reason_rest: "Reason: rest",
  reason_g_league: "Reason: G League",
  missed_games: "Games missed in a row",
  missed_last: "Missed the last game",
  missed_not_listed: "Missed games, but not on the report",
  in_doubt_last_game: "In doubt before the last game",
  cleared: "No longer on the report",
  played_share_last10: "Share of the last 10 games he played",
  played_share_season: "Share of the season he played",
  recent_minutes: "Minutes in the recent games",
  last_minutes: "Minutes in the last game",
  status_level: "His place on the injury report",
  same_reason: "Same injury as in the last report",
  reason_managed: "Reason: rest or load",
  last_level: "His last report before the last game",
  status_share: "How often such a report plays",
  status_share_player: "How often he plays with such a report",
  status_share_team: "How often his team plays such a report",
  back_to_back_share: "How often he plays 2 days in a row",
  absent_last: "Absent from the last game",
  days_since_game: "Days since his last game",
  games_in_a_row: "Games played in a row",
  bench_share_last10: "Share of the last 10 games on the bench without playing",
  bench_last: "On the bench without playing, last game",
  career_games: "Games in his career",
  minutes_last3: "Minutes, last 3 games",
  minutes_season: "Minutes, this season",
  minutes_7_days: "Minutes in the last 7 days",
  others_minutes: "Minutes of the team mates who can play",
  rank_healthy: "His place among the players who can play",
  team_rest: "Rest days of the team",
  team_games: "Games of the team this season",
  gap_top10: "Distance of the team from place 10",
  gap_top6: "Distance of the team from place 6",
  similar_minutes: "Minutes in games with the same team mates",
  last_start: "Started the last game",
  bench_gap: "Starts left free by absent players",
  same_position_gap: "Minutes left free in his position",
  team_back_to_back: "The team played the day before",
  play_chance: "Chance that he plays",
  back_to_back_minutes: "Usual minutes, if the team played the day before",
  team_minutes: "Minutes since he joined the team",
  shots_rate: "Shots for each minute",
  free_throws_rate: "Free throws for each minute",
  opponent_rate: "How much the opponent allows",
  diff_elo: "Team rating (Elo)",
  elo_probability: "Win chance from the team rating (Elo)",
  diff_plan: "Production of the usual rotation",
  diff_missing: "Production of missing players",
  diff_lineup_value: "Value of the players who can play",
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
  // "points_decay50": an average in which a game loses half of its weight after 50 games. "points_scaled": his usual points,
  // for the minutes that are free when team mates are out.
  const [, average, half] = /^(.+)_decay(\d+)$/.exec(feature) ?? [];
  if (average && half && PLAYER_STAT[average]) return `${PLAYER_STAT[average]}, a game counts half after ${half} games`;
  const [, scaled] = /^(.+)_scaled$/.exec(feature) ?? [];
  if (scaled && PLAYER_STAT[scaled]) return `${PLAYER_STAT[scaled]}, adjusted for who can play`;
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
