// The 48 minutes as 12 blocks of 4 minutes. Each block has exactly 5 players.
export const BLOCKS = 12;
export const BLOCK_MINUTES = 4;
export const BLOCKS_PER_QUARTER = 3;
const ON_COURT = 5;
const MAX_RUN = 3;

// The rows of the timeline from the lineups of the backend (5 player ids in each block).
// A player who plays block 0 starts. The minutes are the blocks played times 4.
export const rowsFromLineups = (lineups: string[][], nameOf: Map<string, string>) => {
    const ids = [...new Set(lineups.flat())];
    return ids
        .map((id) => {
            const blocks = lineups.map((lineup) => lineup.includes(id));
            return { id, name: nameOf.get(id) ?? id, minutes: blocks.filter(Boolean).length * BLOCK_MINUTES, starter: blocks[0] ?? false, blocks };
        })
        .sort((a, b) => b.minutes - a.minutes);
};

type RotationPlayer = { id: number; minutes: number; starter: boolean };

// For each player (same order as the input), true when the player is on court in that block.
// Rules: starters play block 0. Every player gets exactly minutes / 4 blocks. Each block takes the 5 players
// with the most blocks left. A soft rule: a player who played 3 blocks in a row rests, unless he must play.
// If the soft rule leaves no valid plan, the plain rule is used. Minutes must be multiples of 4 and add up to 240.
export const buildRotation = (players: RotationPlayer[]): boolean[][] => {
    const build = (limitRuns: boolean): boolean[][] | undefined => {
        const left = players.map((player) => player.minutes / BLOCK_MINUTES);
        const run = players.map(() => 0);
        const lastPlayed = players.map(() => -1);
        const on = players.map(() => [] as boolean[]);
        for (let block = 0; block < BLOCKS; block++) {
            const blocksLeft = BLOCKS - block;
            const tired = (i: number) => (limitRuns && run[i] >= MAX_RUN && left[i] < blocksLeft ? 1 : 0);
            const order = players
                .map((_, i) => i)
                .sort((a, b) => tired(a) - tired(b) || left[b] - left[a] || lastPlayed[a] - lastPlayed[b] || a - b);
            const chosen = block === 0 ? order.filter((i) => players[i].starter) : order.slice(0, ON_COURT);
            if (chosen.length !== ON_COURT || chosen.some((i) => left[i] <= 0)) return undefined;
            players.forEach((_, i) => {
                const plays = chosen.includes(i);
                on[i].push(plays);
                run[i] = plays ? run[i] + 1 : 0;
                if (plays) {
                    left[i] -= 1;
                    lastPlayed[i] = block;
                }
            });
        }
        return left.every((value) => value === 0) ? on : undefined;
    };
    return build(true) ?? build(false) ?? [];
};
