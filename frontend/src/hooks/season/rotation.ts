// The 48 minutes as 12 blocks of 4 minutes. Each block has exactly 5 players.
export const BLOCKS = 12;
export const BLOCK_MINUTES = 4;
export const BLOCKS_PER_QUARTER = 3;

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
