import { useEffect, useState } from "react";
import { lastName } from "../lib/format";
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
export function assignSlots(ids: string[], positionOf: (id: string) => string): { id: string; slot: string }[] {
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

// The game minute where the player's current stint started: he is on court from that minute to the current block.
function stintStart(lineups: string[][], block: number, id: string, blockMinutes: number) {
  let start = block;
  while (start > 0 && lineups[start - 1]!.includes(id)) start -= 1;
  return start * blockMinutes;
}

// A slider over the 48 minutes. The court shows the 5 players on court at the chosen minute, from the MDP lineups.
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
  const previous = block > 0 ? lineups[block - 1]! : [];
  const entering = block > 0 ? lineup.filter((id) => !previous.includes(id)) : [];
  const leaving = block > 0 ? previous.filter((id) => !lineup.includes(id)) : [];
  // Minute 48 is the final buzzer: it shows the last lineup, in the 4th quarter.
  const quarter = Math.min(4, Math.floor(minute / 12) + 1);
  const name = (id: string) => players.get(id)?.name ?? id;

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
      // The orange ring stays for the whole block of the change; "enters now" only on the minute of the change.
      detail: entering.includes(id) && minute === since ? "enters now" : `on since ${since}'`,
      highlight: entering.includes(id),
    };
  });

  return (
    <div className="game-clock">
      <Court starters={starters} label={`On court at minute ${minute}: ${lineup.map(name).join(", ")}`} />
      <div className="game-clock-controls">
        <div className="game-clock-time">
          <span className="game-clock-q">Q{quarter}</span>
          <span className="num">{minute}'</span>
          <span className="faint">{minute >= GAME_MINUTES ? "final buzzer" : "of 48"}</span>
        </div>
        <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <button
            className="btn small"
            onClick={() => {
              if (minute >= GAME_MINUTES) onMinute(0);
              setPlaying(!playing);
            }}
            aria-label={playing ? "Pause" : "Play the game"}
          >
            {playing ? "Pause" : "Play"}
          </button>
          <input
            type="range"
            className="game-clock-range"
            min={0}
            max={GAME_MINUTES}
            step={1}
            value={minute}
            onChange={(e) => {
              setPlaying(false);
              onMinute(Number(e.target.value));
            }}
            aria-label="Game minute"
            aria-valuetext={`Quarter ${quarter}, minute ${minute}`}
          />
          <Segmented small label="Play speed" value={speed} onChange={setSpeed} options={SPEEDS.map((v) => ({ value: v, label: `${v}x` }))} />
        </div>
        <p className="dim" style={{ fontSize: 13, margin: 0 }}>
          {block === 0 ? (
            <>The starting five.</>
          ) : entering.length ? (
            <>
              At {block * blockMinutes}': <b className="mint">in</b> {entering.map((id) => lastName(name(id))).join(", ")}, <b className="ball">out</b>{" "}
              {leaving.map((id) => lastName(name(id))).join(", ")}.
            </>
          ) : (
            <>No change at {block * blockMinutes}': the same five play on.</>
          )}
        </p>
      </div>
    </div>
  );
}
