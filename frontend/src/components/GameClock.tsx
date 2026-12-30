import { useEffect, useState } from "react";
import { lastName } from "../lib/format";
import { benchChanges, clockText } from "../lib/subs";
import { Court, type CourtStarter } from "./Court";
import { Segmented } from "./ui";

const GAME_MINUTES = 48;
const SLOTS = ["G", "G", "F", "F", "C"] as const;
// Play moves one game minute at a time. At 1x a minute takes 300 ms, so the 48 minutes take about 14 seconds.
const TICK_MS = 300;
const SPEEDS = ["1", "1.5", "2"] as const;
type Speed = (typeof SPEEDS)[number];

type ClockPlayer = { name: string; position: string };

// Puts the 5 players of a lineup in the G, G, F, F and C spots of the court. A player goes to a spot of his own
// position when one is free; the others fill the spots left, so he shows "off position" on the court.
function assignSlots(ids: string[], positionOf: (id: string) => string): { id: string; slot: string }[] {
  const free = [...SLOTS] as string[];
  const placed: { id: string; slot: string }[] = [];
  const rest: string[] = [];
  for (const id of ids) {
    const i = free.findIndex((slot) => positionOf(id).includes(slot));
    if (i >= 0) placed.push({ id, slot: free.splice(i, 1)[0]! });
    else rest.push(id);
  }
  rest.forEach((id, i) => placed.push({ id, slot: free[i] ?? "C" }));
  return placed;
}

// "Garza" or "Garza, Harper and Walsh".
export const nameList = (names: string[]) => (names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`);

// The game minute where the player's current stint started: he is on court from that minute to the current block.
function stintStart(lineups: string[][], block: number, id: string, blockMinutes: number) {
  let start = block;
  while (start > 0 && lineups[start - 1]!.includes(id)) start -= 1;
  return start * blockMinutes;
}

// The game clock of the bench: the court shows the 5 players on court at the chosen minute, and the next change is below it.
export function GameClock({
  lineups,
  players,
  minute,
  onMinute,
}: {
  lineups: string[][];
  players: Map<string, ClockPlayer>;
  minute: number;
  onMinute: (minute: number) => void;
}) {
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<Speed>("1");
  const blockMinutes = GAME_MINUTES / lineups.length;
  const block = Math.min(lineups.length - 1, Math.floor(minute / blockMinutes));
  const lineup = lineups[block] ?? [];
  const entering = block > 0 ? lineup.filter((id) => !lineups[block - 1]!.includes(id)) : [];
  const changes = benchChanges(lineups, blockMinutes);
  const now = changes.find((c) => c.minute === block * blockMinutes);
  const next = changes.find((c) => c.minute > minute);
  const before = [...changes].reverse().find((c) => c.minute < minute);
  // Minute 48 is the final buzzer: it shows the last lineup, in the 4th quarter.
  const quarter = Math.min(4, Math.floor(minute / 12) + 1);
  const clock = `${quarter * 12 - minute}:00`;
  const name = (id: string) => players.get(id)?.name ?? id;
  const list = (ids: string[]) => nameList(ids.map((id) => lastName(name(id))));
  const go = (to: number) => {
    setPlaying(false);
    onMinute(to);
  };

  // Play moves one minute at a time and stops at the final buzzer, minute 48.
  useEffect(() => {
    if (!playing) return;
    if (minute >= GAME_MINUTES) {
      setPlaying(false);
      return;
    }
    const timer = setTimeout(() => onMinute(minute + 1), TICK_MS / Number(speed));
    return () => clearTimeout(timer);
  }, [playing, minute, speed, onMinute]);

  const starters: CourtStarter[] = assignSlots(lineup, (id) => players.get(id)?.position ?? "").map(({ id, slot }) => {
    const since = stintStart(lineups, block, id, blockMinutes);
    return {
      id,
      name: name(id),
      slot,
      position: players.get(id)?.position ?? "",
      minutes: minute - since,
      // The orange ring stays for the whole block of the change; "comes in" only on the minute of the change.
      detail: minute === 0 ? "starts" : minute === since ? "comes in" : `on ${minute - since} min`,
      highlight: entering.includes(id),
    };
  });

  return (
    <div className="game-clock">
      <div className="game-clock-time">
        <span className="game-clock-q">Q{quarter}</span>
        <span className="num">{clock}</span>
        <span className="faint">{minute >= GAME_MINUTES ? "game over" : "left in the quarter"}</span>
      </div>
      <Court starters={starters} label={`On court in quarter ${quarter} with ${clock} left: ${lineup.map(name).join(", ")}`} />
      <div className="game-clock-controls">
        <div className="bench-now" role="status">
          {block === 0 ? (
            <p>
              <b>The starting five.</b>
            </p>
          ) : now ? (
            <p>
              <b className="mint">In:</b> {list(now.in)}. <b className="ball">Out:</b> {list(now.out)}.
            </p>
          ) : (
            <p>
              <b>No change.</b> The same five play on.
            </p>
          )}
        </div>
        <input
          type="range"
          className="game-clock-range"
          min={0}
          max={GAME_MINUTES}
          step={1}
          value={minute}
          onChange={(e) => go(Number(e.target.value))}
          aria-label="Game clock"
          aria-valuetext={`Quarter ${quarter}, ${clock} left`}
        />
        <div className="bench-steps">
          <button className="btn small" onClick={() => go(before?.minute ?? 0)} disabled={minute === 0}>
            Back
          </button>
          <button
            className="btn small primary"
            onClick={() => next && go(next.minute)}
            disabled={!next}
            aria-label={next ? `Next change: quarter ${next.quarter}, ${clockText(next)}` : "No more changes"}
          >
            {next ? "Next change" : "No more changes"}
          </button>
        </div>
        <div className="bench-steps">
          <button
            className="btn small"
            onClick={() => {
              if (minute >= GAME_MINUTES) onMinute(0);
              setPlaying(!playing);
            }}
          >
            {playing ? "Pause" : "Play the game"}
          </button>
          <Segmented small label="Play speed" value={speed} onChange={setSpeed} options={SPEEDS.map((v) => ({ value: v, label: `${v}x` }))} />
        </div>
      </div>
    </div>
  );
}
