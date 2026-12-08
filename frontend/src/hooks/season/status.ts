export type Result = { us: number; them: number };
export type Results = Record<number, Result>;

export const production = (points: number, rebounds: number, assists: number) => points + 1.2 * rebounds + 1.5 * assists;

// What the coach knows about a player before the next game. It comes from the backend.
export type PlayerStatus = {
    // His minutes in his last 3 played games within the 7 days before the game.
    fatigue: number;
    // Days without a game. 0 means the player played yesterday.
    rest: number;
    // Production per game in the last 3 games minus the last 10. 2 means 2 more per game.
    form: number;
};

// A player with this many minutes in the recent games is tired. So is a player with no rest day.
const TIRED_MINUTES = 100;

export const isTired = (status: PlayerStatus) => status.fatigue >= TIRED_MINUTES || status.rest === 0;
