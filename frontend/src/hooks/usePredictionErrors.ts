import { useMemo } from "react";
import type { PredictionErrorGame } from "../api/season";

const sum = (values: number[]) => values.reduce((total, value) => total + value, 0);

// The totals and the running series of the played games (the first "played" rows).
// The MAE pools the absolute errors over the players. It does not average the game means.
const usePredictionErrors = (rows: PredictionErrorGame[], played: number) =>
    useMemo(() => {
        const games = rows.slice(0, played);
        if (games.length === 0) return undefined;
        const players = sum(games.map((game) => game.stats.players));
        const total = sum(games.map((game) => game.availability.total));
        const correct = games.filter((game) => game.correct).length;

        let correctSoFar = 0;
        let pointsSoFar = 0;
        let playersSoFar = 0;
        const running = games.map((game, i) => {
            if (game.correct) correctSoFar += 1;
            pointsSoFar += game.stats.points;
            playersSoFar += game.stats.players;
            return {
                accuracy: correctSoFar / (i + 1),
                pointsMae: playersSoFar === 0 ? 0 : pointsSoFar / playersSoFar,
            };
        });

        return {
            count: games.length,
            correct,
            accuracy: correct / games.length,
            logLoss: sum(games.map((game) => game.log_loss)) / games.length,
            brier: sum(games.map((game) => game.brier)) / games.length,
            pointsMae: sum(games.map((game) => game.stats.points)) / players,
            reboundsMae: sum(games.map((game) => game.stats.rebounds)) / players,
            assistsMae: sum(games.map((game) => game.stats.assists)) / players,
            availabilityAccuracy: sum(games.map((game) => game.availability.hits)) / total,
            alwaysPlays: sum(games.map((game) => game.availability.played)) / total,
            running,
            last: games.slice(-5).reverse().map((game) => ({
                ...game,
                pointsMae: game.stats.players === 0 ? 0 : game.stats.points / game.stats.players,
            })),
        };
    }, [rows, played]);

export default usePredictionErrors;
