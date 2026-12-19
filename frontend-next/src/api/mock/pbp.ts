// The real play-by-play of each Boston game, extracted by scripts/extract_data.py (about 40 KB a game).
// Each game file loads only when its game is opened.
import type { PlayByPlay, PlayEvent } from "../types";

type Raw = {
  game_id: string;
  names: Record<string, string>;
  periods: PlayByPlay["periods"];
  events: [number, number, string, number, string, string, number, number, number | null, number | null, number][];
};

const FILES = import.meta.glob<Raw>("../../data/pbp/*.json", { import: "default" });

// Regulation periods last 12 minutes, overtime periods 5.
export const periodStart = (period: number) => (period <= 4 ? (period - 1) * 720 : 2880 + (period - 5) * 300);
const periodLength = (period: number) => (period <= 4 ? 720 : 300);

export async function playByPlay(gameId: string): Promise<PlayByPlay> {
  const load = FILES[`../../data/pbp/${gameId}.json`];
  if (!load) throw { status: 404, detail: `No play-by-play for game ${gameId}.` };
  const raw = await load();
  const events: PlayEvent[] = raw.events.map(([period, left, kind, side, person, description, us, them, x, y, made]) => ({
    period,
    seconds_left: left,
    elapsed: periodStart(period) + periodLength(period) - left,
    kind,
    side: side === 1 ? "us" : side === 0 ? "them" : null,
    person_id: person,
    description,
    score_us: us,
    score_them: them,
    shot: x !== null && y !== null ? { x, y, made: made === 1 } : null,
  }));
  const last = Math.max(...raw.periods.map((p) => p.period));
  return { game_id: raw.game_id, names: raw.names, periods: raw.periods, events, length: periodStart(last) + periodLength(last) };
}
