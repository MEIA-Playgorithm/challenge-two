import type { Algorithm } from "../api";

const WEEKDAY = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// The readable name of each algorithm of the ML service.
export const ALGORITHM_NAME: Record<Algorithm, string> = { linear_regression: "Linear regression", ridge: "Ridge regression", two_stage_ridge: "Ridge regression in 2 steps" };

// A season by its start year: 2025 is "2025-26".
export const season = (start: number) => `${start}-${String((start + 1) % 100).padStart(2, "0")}`;

export function day(date: string, withWeekday = true): string {
  const d = new Date(`${date}T12:00:00Z`);
  const base = `${d.getUTCDate()} ${MONTH[d.getUTCMonth()]}`;
  return withWeekday ? `${WEEKDAY[d.getUTCDay()]} ${base}` : base;
}

export function longDay(date: string): string {
  const d = new Date(`${date}T12:00:00Z`);
  return `${day(date)} ${d.getUTCFullYear()}`;
}

// The whole percent comes from the number with 1 decimal, because some routes send 3 decimals and others send all of them.
export const pct = (x: number, digits = 0) => (digits ? `${(x * 100).toFixed(digits)}%` : `${Math.round(Number((x * 100).toFixed(1)))}%`);
export const signed = (x: number, digits = 1) => {
  const text = x.toFixed(digits);
  if (Number(text) === 0) return text.replace("-", ""); // never "-0.0" or "+0.0"
  return x > 0 ? `+${text}` : text;
};
export const gameCount = (n: number) => `${n} ${n === 1 ? "game" : "games"}`;
export const f1 = (x: number | null | undefined) => (x === null || x === undefined ? "n/a" : x.toFixed(1));

export function lastName(name: string) {
  const parts = name.split(" ");
  const tail = parts[parts.length - 1] ?? name;
  return /^(Jr\.|Sr\.|II|III|IV)$/.test(tail) ? (parts[parts.length - 2] ?? name) : tail;
}

// Short names for a list of players. 2 players with the same last name get their initial: "L. James" and "B. James".
export function shortNames(players: { player_id: string; name: string }[]): Map<string, string> {
  const short = (name: string) => {
    const same = players.filter((o) => o.name !== name && lastName(o.name) === lastName(name));
    if (!same.length) return lastName(name);
    // As many letters of the first name as it takes: Jalen and Jaylin Williams are "Jal." and "Jay.".
    const first = name.split(" ")[0]!;
    let n = 1;
    while (n < first.length && same.some((o) => o.name.startsWith(name.slice(0, n)))) n += 1;
    return `${first.slice(0, n)}${n < first.length ? "." : ""} ${lastName(name)}`;
  };
  return new Map(players.map((p) => [p.player_id, short(p.name)]));
}

export function reportTime(stamp: string | null | undefined) {
  if (!stamp) return "no report";
  const [date, time] = stamp.split("T");
  return `${time?.slice(0, 5)} on ${day(date ?? "", false)}`;
}

export function bytes(n: number) {
  if (n >= 1e9) return `${(n / 1e9).toFixed(1)} GB`;
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(n / 1e3))} KB`;
}

export function addDaysIso(date: string, days: number) {
  const d = new Date(`${date}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

// Names as a sentence part: "Brown, White and Queta".
export const nameList = (names: string[]) => (names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`);

// The letter of a position as a word.
export const POSITION: Record<string, string> = { G: "Guard", F: "Forward", C: "Centre" };

// The chance that a player plays, only when it is not sure: "45% to play".
export const playWords = (p: { play_chance?: number | null } | undefined): string | null =>
  p?.play_chance != null && p.play_chance > 0.1 && p.play_chance < 0.9 ? `${pct(p.play_chance)} to play` : null;
