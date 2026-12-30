// The plain words of the Game plan page: what a change does, what a plan changes and why the model favours a team.
import type { Driver, GamePlayers, GameRead, Lock, PlanRequest, PlanScore, Stat, WinChance } from "../api";
import { lastName } from "../lib/format";
import type { PlanDraft, TriedPlan } from "../state/replay";

export const RECOMMENDED = "Recommended plan";

// The first plan is always the recommended one, also when the browser tab kept a plan with an older name.
export const planName = (tried: TriedPlan[], i: number) => (i === 0 ? RECOMMENDED : (tried[i]?.label ?? RECOMMENDED));

export const nameList = (names: string[]) => (names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`);

export const playerName = (roster: GamePlayers) => (id: string) => lastName(roster.players.find((p) => p.player_id === id)?.name ?? id);

const LOCK_TEXT: Record<Lock, string> = { out: "out", starter: "starts", in: "can play" };
const STYLE_TEXT: Record<string, string> = { balanced: "balanced style", scoring: "more scoring", rebounding: "more rebounding", playmaking: "more passing" };

// What 1 request changes against another, in a few words for each change.
export function changesOf(next: PlanDraft | PlanRequest, before: PlanRequest, name: (id: string) => string): string[] {
  const parts: string[] = [];
  for (const [id, lock] of Object.entries(next.locks)) if (before.locks[id] !== lock) parts.push(`${name(id)} ${LOCK_TEXT[lock]}`);
  for (const id of Object.keys(before.locks)) if (!next.locks[id]) parts.push(`${name(id)} back to auto`);
  if (JSON.stringify(next.profile) !== JSON.stringify(before.profile)) parts.push(typeof next.profile === "string" ? (STYLE_TEXT[next.profile] ?? next.profile) : "your own style mix");
  if (next.max_rotation !== before.max_rotation) parts.push(`at most ${next.max_rotation} players`);
  if (JSON.stringify(next.caps) !== JSON.stringify(before.caps)) parts.push(Object.keys(next.caps).length ? "other minute limits" : "no minute limits");
  return parts;
}

export type MinuteChange = { id: string; change: number };

// Whose minutes a plan moves against another plan, from the largest change to the smallest.
export function minuteChanges(next: PlanScore, before: PlanScore): MinuteChange[] {
  const minutes = (s: PlanScore) => new Map(s.result.plan?.minutes.map((m) => [m.player_id, m.minutes]) ?? []);
  const a = minutes(before);
  const b = minutes(next);
  return [...new Set([...a.keys(), ...b.keys()])]
    .map((id) => ({ id, change: (b.get(id) ?? 0) - (a.get(id) ?? 0) }))
    .filter((x) => x.change !== 0)
    .sort((x, y) => Math.abs(y.change) - Math.abs(x.change));
}

// The gap between 2 win chances in points, from the rounded numbers on the screen, so the arithmetic adds up.
export const pointsBetween = (next: number, before: number) => Math.round((next - before) * 1000) / 10;

// Who the plan leaves out although the injury report does not: the win chance before the plan counts him as playing.
export function unreportedOut(score: PlanScore, roster: GamePlayers): string[] {
  const out = new Set(score.result.players.filter((p) => !p.can_start).map((p) => p.player_id));
  return roster.players.filter((p) => out.has(p.player_id) && p.status !== "Out" && p.status !== "Doubtful" && p.prediction?.source === "model").map((p) => lastName(p.name));
}

// The part of the change of a plan that comes from the players it leaves out, in points of margin.
export const missingPush = (score: PlanScore, read: GameRead) => score.margin_change - read.production_weight * score.production_change;

export function verdict(p: number): "favourite" | "close" | "underdog" {
  return p >= 0.55 ? "favourite" : p <= 0.45 ? "underdog" : "close";
}

// 1 reason of the win chance in a plain sentence. The value at the end of the label is the number behind it.
// A driver that this function does not know keeps the words of the backend, without the technical ending.
export function driverText(d: Driver, us: string, them: string, home: boolean): string {
  const raw = /:\s*([+-]?\d+(?:\.\d+)?)$/.exec(d.label)?.[1];
  const value = raw === undefined ? null : Number(raw);
  const up = d.points >= 0;
  const better = up ? us : them;
  // The sentence names a team only when its number and its push point the same way.
  const agrees = value !== null && value >= 0 === up;
  if (d.feature === "diff_elo") return agrees ? `${better} has the stronger results over time, last season included` : "Results of both teams over time";
  if (d.feature === "diff_season_margin") return agrees ? `${better} is ${Math.abs(value).toFixed(1)} points per game better this season` : "Results of both teams this season";
  if (d.feature === "diff_plan") return `${better} has more strength in the players who are fit`;
  const rest = /^(home|away)_(rest_days|back_to_back)$/.exec(d.feature);
  if (rest) {
    const team = (rest[1] === "home") === home ? us : them;
    if (rest[2] !== "rest_days" || value === null) return `Rest of ${team}`;
    if (value >= 14) return `${team} comes in after a long rest`; // the backend counts 14 days at most
    return value === 1 ? `${team} played yesterday` : `${team} last played ${value} days ago`;
  }
  if (/_games_played$/.test(d.feature)) return "The moment of the season";
  return d.label.replace(/, you minus them/, "").replace(/:\s*[+-]?\d+(?:\.\d+)?$/, "");
}

// The home court and the inputs with a small push, in 1 sentence.
export const restText = (win: WinChance) => (win.intercept >= 0 === win.home ? `Playing ${win.home ? "at home" : "away"}, and smaller things` : "Smaller things together");

export const STAT_WORD: Record<Stat, string> = { points: "scoring", rebounds: "rebounding", assists: "passing" };

// What the coach can do about a need of the game.
export const NEED_ACTION: Record<Stat, string> = {
  points: "Give minutes to your scorers.",
  rebounds: "Give minutes to your best rebounders.",
  assists: "Give minutes to your best passers.",
};
