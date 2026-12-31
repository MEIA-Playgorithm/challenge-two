// The reasons of a win chance in plain words, for a coach.
// The backend sends each reason as a "driver": a label with a number, and its push on the margin in points.
import type { Driver, WinChance } from "../api";

export type Sides = { us: string; them: string; home: boolean };

// Under this many points, a reason is too small to show as a reason.
export const SMALL_PUSH = 0.5;

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

// The number at the end of a label: "Rest days of the away team: 3" is 3.
const numberOf = (label: string) => Number(/: ([+-]?[\d.]+)$/.exec(label)?.[1] ?? NaN);

function restSentence(team: string, days: number) {
  if (!Number.isFinite(days)) return `The rest of ${team} before the game`;
  if (days <= 1) return `${team} played the day before`;
  if (days >= 14) return `${team} has not played for 2 weeks or more`;
  return `${team} had ${plural(days - 1, "day")} off before this game`;
}

// One driver as 1 plain sentence. The points decide which team it helps: the number in the label is only the first of
// the inputs behind the push, so it can point the other way. It is shown only when it agrees with the points.
export function reasonSentence({ feature, label, points }: Driver, { us, them, home }: Sides): string {
  const better = points >= 0 ? us : them;
  const value = numberOf(label);
  switch (feature) {
    case "diff_impact":
    case "diff_elo":
    case "diff_previous_margin":
    case "diff_previous_win":
      return `${better} has been the stronger team over this season and the last`;
    case "diff_season_margin":
    case "diff_opponent_adjusted_margin":
    case "diff_last5_margin":
    case "diff_last10_margin": {
      const agrees = feature === "diff_season_margin" && value * points > 0;
      return `${better} has the better results this season${agrees ? ` (${Math.abs(value).toFixed(1)} points per game better)` : ""}`;
    }
    case "diff_lineup_value":
    case "diff_plan":
    case "diff_missing":
      return `${better} has the stronger group of players available`;
    case "home_rest_days":
    case "home_back_to_back":
      return restSentence(home ? us : them, feature === "home_rest_days" ? value : NaN);
    case "away_rest_days":
    case "away_back_to_back":
      return restSentence(home ? them : us, feature === "away_rest_days" ? value : NaN);
    default: {
      // A new input of the model: its name without the number, never an empty line.
      const name = label.split(/, you minus them|:/)[0]?.replaceAll("_", " ").trim() || "Another input";
      return `${name.charAt(0).toUpperCase()}${name.slice(1)} favours ${better}`;
    }
  }
}

export type Reason = { text: string; points: number }; // more than 0 helps us

const daysOff = (days: number) => (days >= 14 ? "2 weeks or more" : plural(Math.max(0, days - 1), "day"));

// All the reasons of a win chance, the largest first. Their points add up to the margin.
// The rest of the 2 teams is 1 reason, because each push alone only means something against the other. With the same
// rest, their sum is a part of the home edge. So is the number of games played, which helps no team by itself.
export function reasonsOf(w: WinChance, us: string, them: string): Reason[] {
  const sides: Sides = { us, them, home: w.home };
  const drivers = w.drivers ?? [];
  const homeRest = drivers.find((d) => d.feature === "home_rest_days");
  const awayRest = drivers.find((d) => d.feature === "away_rest_days");
  let edge = w.intercept;
  const rows: Reason[] = [];
  for (const d of drivers) {
    if (homeRest && awayRest && (d === homeRest || d === awayRest)) continue;
    if (d.feature === "home_games_played" || d.feature === "away_games_played") {
      edge += d.points;
      continue;
    }
    rows.push({ text: reasonSentence(d, sides), points: d.points });
  }
  if (homeRest && awayRest) {
    const [home, away] = [numberOf(homeRest.label), numberOf(awayRest.label)];
    const points = homeRest.points + awayRest.points;
    if (home === away) edge += points;
    else rows.push({ text: `Days off before the game: ${us} ${daysOff(w.home ? home : away)}, ${them} ${daysOff(w.home ? away : home)}`, points });
  }
  rows.push({ text: `Home court of ${w.home ? us : them}, and smaller things`, points: edge });
  return rows.sort((a, b) => Math.abs(b.points) - Math.abs(a.points));
}

// How strong the favourite is, in words. The team is the subject: "Boston is the favourite".
export function chanceWords(p: number): string {
  if (p >= 0.75) return "the clear favourite";
  if (p >= 0.6) return "the favourite";
  if (p >= 0.53) return "the slight favourite";
  if (p > 0.47) return "level with the opponent";
  if (p > 0.4) return "the slight underdog";
  if (p > 0.25) return "the underdog";
  return "the clear underdog";
}

// A chance as games: 0.63 is "about 6 times in 10".
export function timesInTen(p: number): string {
  if (p > 0.95) return "more than 9 times in 10";
  if (p < 0.05) return "less than 1 time in 10";
  const n = Math.round(p * 10);
  return `about ${n} ${n === 1 ? "time" : "times"} in 10`;
}

// A margin as a result: 4.8 is "a 5-point win", -0.2 is "a level game".
export function marginWords(margin: number): string {
  const n = Math.abs(Math.round(margin));
  return n === 0 ? "a level game" : `a ${n}-point ${margin > 0 ? "win" : "loss"}`;
}

// The reason a player is out, without the codes of the report: "Injury/Illness - Right Achilles; Repair" is "Right Achilles, repair".
export const shortReason = (reason: string) =>
  reason
    .replace(/^Injury\/Illness - /, "")
    .replace(/;\s*(\S)/g, (_, first: string) => `, ${first.toLowerCase()}`)
    .trim();
