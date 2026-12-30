import type { Algorithm } from "../api";

const WEEKDAY = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// The readable name of each algorithm of the ML service.
export const ALGORITHM_NAME: Record<Algorithm, string> = { linear_regression: "Linear regression", ridge: "Ridge regression" };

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

export const pct = (x: number, digits = 0) => `${(x * 100).toFixed(digits)}%`;
export const signed = (x: number, digits = 1) => `${x >= 0 ? "+" : ""}${x.toFixed(digits)}`;
export const gameCount = (n: number) => `${n} ${n === 1 ? "game" : "games"}`;
export const f1 = (x: number | null | undefined) => (x === null || x === undefined ? "n/a" : x.toFixed(1));

export function lastName(name: string) {
  const parts = name.split(" ");
  const tail = parts[parts.length - 1] ?? name;
  return /^(Jr\.|Sr\.|II|III|IV)$/.test(tail) ? (parts[parts.length - 2] ?? name) : tail;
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
