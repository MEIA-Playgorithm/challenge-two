// The changes of a substitution order: who comes in and who goes out, and when.
const QUARTER = 12;

export type BenchChange = { quarter: number; minute: number; left: number; in: string[]; out: string[] };

// lineups holds the 5 players of each block. The first block is the starting five, so it is not a change.
export function benchChanges(lineups: string[][], blockMinutes: number): BenchChange[] {
  return lineups.slice(1).flatMap((five, i) => {
    const before = lineups[i]!;
    const minute = (i + 1) * blockMinutes;
    const change = {
      quarter: Math.floor(minute / QUARTER) + 1,
      minute,
      left: QUARTER - (minute % QUARTER),
      in: five.filter((id) => !before.includes(id)),
      out: before.filter((id) => !five.includes(id)),
    };
    return change.in.length ? [change] : [];
  });
}

export const clockText = (c: BenchChange) => (c.left === QUARTER ? "Start" : `${c.left}:00 left`);
