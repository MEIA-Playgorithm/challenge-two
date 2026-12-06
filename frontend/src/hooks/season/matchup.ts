import type { Position } from "../../data/season";
import type { PlayerPrediction } from "./predict";

const SLOTS: Position[] = ["G", "G", "F", "F", "C"];

// The likely five of a team: the best predicted production at each position (2 G, 2 F, 1 C).
// A slot with no player left at its position takes the best remaining player of any position.
// This is a prediction. The coach does not choose it. A slot is undefined when the team has fewer than 5 players.
export const likelyStarters = (predictions: PlayerPrediction[]): (PlayerPrediction | undefined)[] => {
    const best = [...predictions].sort((a, b) => b.production - a.production);
    const taken = new Set<PlayerPrediction>();
    const five = SLOTS.map((position) => {
        const pick = best.find((p) => p.player.position === position && !taken.has(p));
        if (pick) taken.add(pick);
        return pick;
    });
    return five.map((pick) => {
        if (pick) return pick;
        const fallback = best.find((p) => !taken.has(p));
        if (fallback) taken.add(fallback);
        return fallback;
    });
};

export type MatchupRow = { slot: Position; ours?: PlayerPrediction; theirs?: PlayerPrediction; edge: number };

// Position by position: our likely starter against the likely starter of the opponent. The edge is our production minus theirs.
export const matchup = (ours: PlayerPrediction[], theirs: PlayerPrediction[]): MatchupRow[] => {
    const ourFive = likelyStarters(ours);
    const theirFive = likelyStarters(theirs);
    return SLOTS.map((slot, i) => ({ slot, ours: ourFive[i], theirs: theirFive[i], edge: (ourFive[i]?.production ?? 0) - (theirFive[i]?.production ?? 0) }));
};
