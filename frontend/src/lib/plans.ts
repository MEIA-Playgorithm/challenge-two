import type { GamePlayer, Locks, PlanScore } from "../api";

// The name of the plan inside a sentence: "the recommended plan", "your plan 1", or the plan "Scoring".
export const planInWords = (name: string) => (name === "Recommended plan" ? "the recommended plan" : name.startsWith("Your ") ? `your ${name.slice(5)}` : `the plan "${name}"`);

// The players with the choices of the coach on top of the report, so a player set Out is out on every page.
export const withChoices = (players: GamePlayer[], locks: Locks): GamePlayer[] =>
  players.map((p) => {
    const lock = locks[p.player_id];
    if (lock === "out" && p.availability > 0) return { ...p, availability: 0, status: "Out", status_reason: "Your choice", play_chance: null, missed_games: 0 };
    if (lock && lock !== "out" && p.availability === 0) return { ...p, availability: 1, status: null, status_reason: "Can play, your choice", play_chance: null, missed_games: 0 };
    return p;
  });

// The players in doubt whom the coach can bring in when too few are left: not Out, with some chance to play and a forecast.
const SOME_CHANCE = 0.1;
export const inDoubt = (players: GamePlayer[], locks: Locks): GamePlayer[] =>
  players.filter((p) => p.availability === 0 && p.status !== "Out" && !locks[p.player_id] && p.prediction && ((p.play_chance ?? 0) >= SOME_CHANCE || p.status === "Questionable"));

// True when the plan of the app wins less than the usual minutes because its players are at the limit of minutes.
// A choice of the coach has its own cost, so it does not count here.
export const shortOfPlayers = ({ win_probability: p, request, result }: PlanScore, usual: number) =>
  p !== null && Object.keys(request.locks).length + Object.keys(request.caps).length === 0 && usual - p >= 0.005 && (result.plan?.minutes.filter((m) => m.minutes >= result.limits.max_player).length ?? 0) >= 3;
