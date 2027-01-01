// Ridge: player predictions. Input: the player features of earlier games. Output: points, rebounds,
// assists and minutes of each player. The predictions come inside GamePlayer and PredictionErrorGame
// (see ../combined.ts). The player roles come from the groups that the role model learned, or from a fixed
// rule of the backend on these predictions when no role model is active.
import type { Range, StatLine } from "../common";

// Ridge: the prediction part of GamePlayer. Pages: Predict, Plan (Rotation), Trades.
export type PlayerPrediction = {
  prediction: { points: number; rebounds: number; assists: number; source: "model" | "average" } | null;
  spread: StatLine | null;
  minutes_prediction: Range | null;
  ranges: { points: Range; rebounds: Range; assists: Range } | null;
  value_per_minute: number | null; // stats per minute times the weights
};

// Ridge: the team stat line, us against them. Part of GameRead. Page: Plan (Matchup).
export type TeamLine = { us: StatLine; them: StatLine };

// Ridge: the error of the stat predictions of one game (MAE). Page: Season (Prediction errors).
export type StatErrors = { points: number; rebounds: number; assists: number; players: number };

// The role part of GamePlayer. Pages: Predict, Player.
export type PlayerRole = { role: string | null };

// The roles of the players of both teams of a game. Page: Models (Player roles).
export type PlayerRoles = {
  learned: boolean; // true: the groups learned from real games. false: the fixed rules
  roles: { role: string; centre: { points_per_36: number; rebounds_per_36: number; assists_per_36: number } }[];
  players: { player_id: string; name: string; own_team: boolean; role: string; x: number; y: number }[];
};
