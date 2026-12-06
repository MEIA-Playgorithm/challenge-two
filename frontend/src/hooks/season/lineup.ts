import type { MinutesLimits } from "../../api/planning";
import type { PlayerPrediction } from "./predict";
import { BLOCKS, BLOCK_MINUTES } from "./rotation";

const GAME_MINUTES = BLOCKS * BLOCK_MINUTES;

// The limits of the minutes plan. They mirror backend/config.yaml decision.minutes. The backend sends the limits of
// the planned game, and past games (no minutes response) use these.
export const DEFAULT_LIMITS: MinutesLimits = { total: 240, min_player: 8, max_player: 36, min_rotation: 8, max_rotation: 10, max_tired: 28, min_starter: 20, step: 4 };

export type Minutes = Record<number, number>;

// Lineup model: predicts the margin of a plan. One coefficient per player (the plus-minus per 48 minutes divided by 5), plus the strength of the game
// (from the win chance of step 1). Each player counts for his share of the 48 minutes, so a player with 48 minutes counts once.
export const planMargin = (predictions: PlayerPrediction[], minutes: Minutes, winChance: number) =>
    (winChance - 0.5) * 20 + predictions.reduce((sum, p) => sum + (p.player.lineupCoefficient * (minutes[p.player.id] ?? 0)) / GAME_MINUTES, 0);

// The default five is the 5 players with the most predicted points.
const defaultFive = (predictions: PlayerPrediction[]) =>
    [...predictions].sort((a, b) => b.points - a.points).slice(0, 5);

// The default plan. The 5 players with the most predicted points start. The rotation is those 5 and the players with the
// most predicted production, up to the largest rotation. Minutes follow the production, in steps, from the floor to the cap
// (starters play at least the starter minimum). Steps then move until the total is right.
export const defaultMinutes = (predictions: PlayerPrediction[], limits: MinutesLimits = DEFAULT_LIMITS): Minutes => {
    const { total, min_player, max_player, min_starter, max_rotation, step } = limits;
    const starters = defaultFive(predictions);
    const others = predictions.filter((p) => !starters.includes(p)).sort((a, b) => b.production - a.production);
    const rotation = [...starters, ...others.slice(0, Math.max(0, max_rotation - starters.length))];
    const floorOf = (p: PlayerPrediction) => (starters.includes(p) ? min_starter : min_player);
    const totalProduction = rotation.reduce((sum, p) => sum + p.production, 0);
    const minutes = new Map(
        rotation.map((p) => {
            const share = totalProduction > 0 ? p.production / totalProduction : 1 / rotation.length;
            const rounded = Math.round((total * share) / step) * step;
            return [p, Math.min(Math.max(rounded, floorOf(p)), max_player)] as const;
        }),
    );
    const byProduction = [...rotation].sort((a, b) => b.production - a.production);
    const sum = () => [...minutes.values()].reduce((acc, value) => acc + value, 0);
    while (sum() < total) {
        const best = byProduction.find((p) => (minutes.get(p) ?? 0) + step <= max_player);
        if (!best) break;
        minutes.set(best, (minutes.get(best) ?? 0) + step);
    }
    while (sum() > total) {
        const worst = [...byProduction].reverse().find((p) => (minutes.get(p) ?? 0) - step >= floorOf(p));
        if (!worst) break;
        minutes.set(worst, (minutes.get(worst) ?? 0) - step);
    }
    return Object.fromEntries(predictions.map((p) => [p.player.id, minutes.get(p) ?? 0]));
};
