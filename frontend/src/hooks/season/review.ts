import type { BoxScore, GamePlayers } from "../../api/season";
import { defaultMinutes, planMargin } from "./lineup";
import { readPlayers } from "./predict";

type Stats = { points: number; rebounds: number; assists: number };

export type ReviewRow = {
    id: string;
    name: string;
    // Undefined when the player has no row in the players of the game.
    position: string | undefined;
    // False when the player sat out the game. Such a row has no error.
    played: boolean;
    // The chance to play before the game. Undefined when the player is not in the players of the game.
    availability: number | undefined;
    minutes: number;
    // Undefined when the player had no earlier game, so there was no prediction.
    predicted: Stats | undefined;
    actual: Stats;
    // Only for a player who played and had a prediction.
    error: Stats | undefined;
};

// The prediction that the models made before the game, against what happened. The rows are the players of the box score.
// The margin is the default plan margin of the lineup model.
export const reviewGame = (players: GamePlayers, box: BoxScore, winChance: number | undefined) => {
    const { players: predictions, technique } = readPlayers(players);
    const rows: ReviewRow[] = box.players
        .map((line) => {
            const item = predictions.find((p) => p.player.playerId === line.player_id);
            const listed = players.players.find((p) => p.player_id === line.player_id);
            const position = listed?.position;
            const actual = { points: line.points ?? 0, rebounds: line.rebounds ?? 0, assists: line.assists ?? 0 };
            const predicted = item && { points: item.points, rebounds: item.rebounds, assists: item.assists };
            const error =
                line.played && predicted
                    ? {
                          points: Math.abs(predicted.points - actual.points),
                          rebounds: Math.abs(predicted.rebounds - actual.rebounds),
                          assists: Math.abs(predicted.assists - actual.assists),
                      }
                    : undefined;
            return { id: line.player_id, name: line.name, position, played: line.played, availability: listed?.availability, minutes: line.minutes ?? 0, predicted, actual, error };
        })
        .sort((a, b) => b.minutes - a.minutes);
    const withError = rows.flatMap((row) => (row.error ? [row.error] : []));
    const mean = (pick: (error: Stats) => number) =>
        withError.length === 0 ? 0 : withError.reduce((sum, error) => sum + pick(error), 0) / withError.length;
    const errors = { points: mean((e) => e.points), rebounds: mean((e) => e.rebounds), assists: mean((e) => e.assists) };
    // A player is expected to play when the chance is 50% or more.
    const rated = rows.flatMap((row) => (row.availability === undefined ? [] : [{ expected: row.availability >= 0.5, played: row.played }]));
    const availabilityHits = rated.filter((row) => row.expected === row.played).length;
    return {
        availabilityHits,
        availabilityTotal: rated.length,
        // The players who really played, among the rated ones. Always predicting "plays" gets this many right.
        availabilityPlayed: rated.filter((row) => row.played).length,
        // The margin needs the real win chance. It is undefined until the chance is loaded.
        predictedMargin: winChance === undefined ? undefined : planMargin(predictions, defaultMinutes(predictions), winChance),
        technique,
        rows,
        hasError: withError.length > 0,
        errors,
        meanError: (errors.points + errors.rebounds + errors.assists) / 3,
    };
};
