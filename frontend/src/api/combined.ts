// Types and routes that return fields from several algorithms. The route and the JSON shape stay as
// the backend serves them. Each part of a type is defined in the folder of its algorithm.
import { getJson } from "./client";
import type { Priorities, GameReason } from "./ahp/types";
import type { Algorithm, Stat, ProfileName } from "./common";
import type { AvailabilityErrors, GameAvailability, PlayerAvailability, PlayerFacts } from "./data/types";
import type { PlanScore, OutcomeErrors, WinChance } from "./linear-regression/types";
import type { PlayerPrediction, PlayerRole, StatErrors, TeamLine } from "./ridge/types";

// Real data (facts, chance to play) + ridge (prediction and role). Pages: Predict, Plan, Trades.
export type GamePlayer = PlayerFacts & PlayerPrediction & PlayerAvailability & PlayerRole;

// The players of a game. Same parts as GamePlayer. Pages: Predict, Plan, Trades.
export type GamePlayers = {
  game_id: string;
  team_id: string;
  date: string;
  algorithm: Algorithm;
  model_versions: Record<string, number>;
  players: GamePlayer[];
  report_time: string | null; // the time of the last injury report that was read
};

// One game of the prediction errors: real data (identity) + linear regression (outcome)
// + ridge (stats) + the chance to play rule. Page: Season (Prediction errors).
export type PredictionErrorGame = {
  game_id: string;
  date: string;
  opponent_id: string;
  home: boolean;
} & OutcomeErrors & {
  stats: StatErrors;
  availability: AvailabilityErrors;
};

// Page: Season (Prediction errors).
export type PredictionErrors = {
  team_id: string;
  game_result_algorithm: Algorithm;
  player_algorithm: Algorithm;
  games: PredictionErrorGame[];
};

// The predictions chained into the planner: matchup needs, their AHP weights, the plan built with them
// and its win chance. Page: Plan (Matchup).
export type GameRead = {
  game_id: string;
  win: WinChance; // linear regression: the game result model, before any plan
  availability: GameAvailability; // backend rule: the chance to play
  team_line: TeamLine; // ridge: the stat line of both teams
  reasons: GameReason[]; // AHP: the needs of the game
  pairs: { a: Stat; b: Stat; value: number }[]; // AHP: the judgments the reasons give
  priorities: Priorities; // AHP: the weights of the needs
  options: { name: ProfileName | "matchup"; score: PlanScore }[]; // linear regression (win chance) of a GA plan: the model plan (matchup weights) first, then the fixed profiles
  smallest_rotation: number | null; // GA: the fewest players whose minute caps fill 240 minutes
  production_weight: number; // linear regression: points of margin for 1 unit of team production
};

// Real data (facts, chance to play) + ridge (prediction and role). Pages: Predict, Plan, Trades.
// GET /season/{team_id}/games/{game_id}/players
// The team_id is the team whose players come back: your team, or the opponent of that game.
// joining: players of other teams that the coach adds to his team, for example after a trade.
export const getGamePlayers = (teamId: string, gameId: string, joining: string[] = []) =>
  getJson<GamePlayers>(`/season/${teamId}/games/${gameId}/players${joining.length ? `?${joining.map((id) => `joining=${encodeURIComponent(id)}`).join("&")}` : ""}`);

// Linear regression (outcome) + ridge (stats) + the chance to play rule. Page: Season (Prediction errors).
// GET /season/{team_id}/prediction-errors (every game of the season; the view keeps the ones before the replay point)
export const getPredictionErrors = (teamId: string) => getJson<PredictionErrors>(`/season/${teamId}/prediction-errors`);

// Linear regression + ridge + AHP (and the GA plan inside the options). Page: Plan (Matchup).
// GET /season/{team_id}/games/{game_id}/game-read
export const getGameRead = (teamId: string, gameId: string) => getJson<GameRead>(`/season/${teamId}/games/${gameId}/game-read`);

// The players of any team on the day of our game, for a trade. Page: Trades.
// GET /season/{team_id}/games/{game_id}/trade/players/{roster_team_id}
export const getTradePlayers = (teamId: string, gameId: string, rosterTeamId: string) =>
  getJson<GamePlayers>(`/season/${teamId}/games/${gameId}/trade/players/${rosterTeamId}`);
