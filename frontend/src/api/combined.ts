// Types and routes that return fields from several algorithms. The route and the JSON shape stay as
// the backend serves them. Each part of a type is defined in the folder of its algorithm.
import { DEMO_GAME_ID, BOS, gameById } from "./mock/facts";
import { gameRead } from "./mock/gameplan";
import { gameOrThrow, gamePlayers, predictionErrors } from "./mock/predict";
import { USE_MOCK } from "../config";
import { checkTeam, getJson, respond } from "./client";
import type { Priorities, GameReason } from "./ahp/types";
import type { Algorithm, Stat, ProfileName } from "./common";
import type { AvailabilityErrors, GameAvailability, PlayerAvailability, PlayerFacts } from "./data/types";
import type { PlanScore, OutcomeErrors, WinChance } from "./linear-regression/types";
import type { PlayerPrediction, StatErrors, TeamLine } from "./ridge/types";
import type { PlayerRole } from "./undecided/types";

// Real data (facts, chance to play) + ridge (prediction) + not decided (role).
// Pages: Predict, Plan, Trades.
export type GamePlayer = PlayerFacts & PlayerPrediction & PlayerAvailability & PlayerRole;

// The players of a game. Same parts as GamePlayer. Pages: Predict, Plan, Trades.
export type GamePlayers = {
  game_id: string;
  team_id: string;
  date: string;
  algorithm: Algorithm;
  model_versions: Record<string, number>;
  players: GamePlayer[];
  report_time?: string | null; // prototype: time of the injury report that was read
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

// Proposed: GET /season/{team_id}/games/{game_id}/game-read. The predictions chained into the planner:
// matchup needs, their AHP weights, the plan built with them and its win chance. Page: Plan (Matchup).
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
  plan_edge: number; // linear regression: log odds per 100% more matchup value than the balanced plan (an assumed lever)
};

// Real data (facts, chance to play) + ridge (prediction) + not decided (role). Pages: Predict, Plan, Trades.
// GET /season/{team_id}/games/{game_id}/players
// The team_id is the team whose players come back: your team, or the opponent of that game.
export const getGamePlayers = (teamId: string, gameId: string) =>
  USE_MOCK
    ? respond<GamePlayers>(
        () => {
          const game = gameOrThrow(gameId);
          if (teamId === BOS) return gamePlayers(game, "us");
          if (teamId === game.opponent_id && gameId === DEMO_GAME_ID) return gamePlayers(game, "them");
          throw { status: 404, detail: "Opponent players are in the prototype data only for Miami on 6 February 2026." };
        },
        { empty: () => ({ game_id: gameId, team_id: teamId, date: gameById(gameId)?.date ?? "", algorithm: "ridge", model_versions: {}, players: [] }), delay: 300 },
      )
    : getJson<GamePlayers>(`/season/${teamId}/games/${gameId}/players`);

// Linear regression (outcome) + ridge (stats) + the chance to play rule. Page: Season (Prediction errors).
// GET /season/{team_id}/prediction-errors
// It returns every game of the season, like the real route; the view keeps the games before the replay point.
export const getPredictionErrors = (teamId: string, playedGames: number) =>
  USE_MOCK
    ? respond<PredictionErrors>(
        () => {
          checkTeam(teamId);
          return predictionErrors(playedGames); // shortcut: the mock only scores the games the view will show
        },
        { empty: () => ({ team_id: teamId, game_result_algorithm: "linear_regression", player_algorithm: "ridge", games: [] }), delay: 700 },
      )
    : getJson<PredictionErrors>(`/season/${teamId}/prediction-errors`); // the real route returns every game; playedGames is mock-only

// Linear regression + ridge + AHP (and the GA plan inside the options). Page: Plan (Matchup).
// Proposed: GET /season/{team_id}/games/{game_id}/game-read. The predictions chained into the planner:
// matchup needs, their AHP weights, the plan built with them and its win chance.
export const getGameRead = (teamId: string, gameId: string) =>
  USE_MOCK
    ? respond<GameRead>(() => {
        checkTeam(teamId);
        return gameRead(gameOrThrow(gameId));
      }, { delay: 600 })
    : getJson<GameRead>(`/season/${teamId}/games/${gameId}/game-read`);
