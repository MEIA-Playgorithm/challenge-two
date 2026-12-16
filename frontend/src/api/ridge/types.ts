// Ridge: player predictions. Input: the player features of earlier games. Output: points, rebounds,
// assists and minutes of each player. Ridge has no route of its own: its parts come inside GamePlayer
// and PredictionErrorGame (see ../combined.ts).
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
export type TeamLine = { us: StatLine; them: StatLine | null };

// Ridge: the error of the stat predictions of one game (MAE). Page: Season (Prediction errors).
export type StatErrors = { points: number; rebounds: number; assists: number; players: number };
