import type { GamePlayer, GamePlayers } from "../../api/season";
import type { Player } from "../../data/season";
import { production, type PlayerStatus } from "./status";

// Half the width of the range of a prediction. The range is value - spread to value + spread.
export type Spread = { points: number; rebounds: number; assists: number };

export type PlayerPrediction = {
    player: Player;
    points: number;
    rebounds: number;
    assists: number;
    production: number;
    // Null for a player with source "average": there is no range.
    spread: Spread | null;
    // "average" means that the model had no input and the average of the player is the prediction.
    source: "model" | "average";
    // The chance that the player plays, from 0 to 1.
    availability: number;
};

// The age used when the backend has none. The Develop young preset needs a number.
export const DEFAULT_AGE = 27;

const toPlayer = (item: GamePlayer): Player => ({
    id: Number(item.player_id),
    playerId: item.player_id,
    name: item.name,
    position: item.position,
    age: item.age,
    minutes: item.minutes ?? 0,
    points: item.points ?? 0,
    rebounds: item.rebounds ?? 0,
    assists: item.assists ?? 0,
    // A lineup of 5 players shares the team margin.
    lineupCoefficient: (item.plus_minus_per_48 ?? 0) / 5,
});

const toStatus = (item: GamePlayer, daysSinceLastGame: number): PlayerStatus => ({
    fatigue: item.fatigue,
    rest: daysSinceLastGame - 1,
    form: item.form,
});

// The players of a game from the backend. Players with no prediction are in "missing": they have no earlier game.
// Before the response arrives, the lists are empty.
export const readPlayers = (response: GamePlayers | undefined) => {
    const players: PlayerPrediction[] = [];
    const statuses: Record<number, PlayerStatus> = {};
    const missing: Player[] = [];
    for (const item of response?.players ?? []) {
        const player = toPlayer(item);
        if (item.prediction === null || item.days_since_last_game === null) {
            missing.push(player);
            continue;
        }
        const { points, rebounds, assists, source } = item.prediction;
        players.push({ player, points, rebounds, assists, production: production(points, rebounds, assists), spread: item.spread, source, availability: item.availability });
        statuses[player.id] = toStatus(item, item.days_since_last_game);
    }
    return { players, statuses, missing, technique: response?.technique };
};
