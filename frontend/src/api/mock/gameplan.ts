// Mock game read: the predictions (availability, player lines, opponent, win model) decide what this
// game needs, the needs become AHP judgments, the planner solves with the AHP weights, and the win
// model gets a push from how well each plan fits the needs.
import type { GamePlayer, GameRead, GameReason, PlanRequest, PlanScore, ProfileName, SeasonGame, Stat, StatLine } from "../index";
import { lastName } from "../../lib/format";
import { TEAMS } from "./facts";
import { LIMITS, ahp, planValue, poolFrom, smallestRotation, solve } from "./plan";
import { MARGIN_SIGMA, gamePlayers, isDemoGame, winChance } from "./predict";

const STATS: Stat[] = ["points", "rebounds", "assists"];
const RHO = 0.04;
// shortcut: an assumed lever, 1 log odds per 25% more matchup value than the balanced plan; a real app fits it on past games.
export const PLAN_EDGE = 4;
// The same push in points of margin: 1 log odds is about MARGIN_SIGMA / 1.7 points.
const POINTS_PER_LOG_ODDS = MARGIN_SIGMA / 1.7;

const sigmoid = (x: number) => 1 / (1 + Math.exp(-x));
const clamp = (x: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, x));
const r1 = (x: number) => Math.round(x * 10) / 10;

// Expected team line: chance to play times predicted stat, scaled so the minutes add up to 240
// (the players listed play more than 240 predicted minutes together). Also the line if everybody played.
function teamLine(players: GamePlayer[]) {
  const expected: StatLine = { points: 0, rebounds: 0, assists: 0 };
  const full: StatLine = { points: 0, rebounds: 0, assists: 0 };
  let minutes = 0;
  let fullMinutes = 0;
  for (const p of players) {
    if (!p.prediction) continue;
    const m = p.minutes_prediction?.value ?? 0;
    minutes += p.availability * m;
    fullMinutes += m;
    for (const s of STATS) {
      expected[s] += p.availability * p.prediction[s];
      full[s] += p.prediction[s];
    }
  }
  for (const s of STATS) {
    expected[s] *= minutes ? 240 / minutes : 1;
    full[s] *= fullMinutes ? 240 / fullMinutes : 1;
  }
  return { expected, full };
}

function reasonsFor(game: SeasonGame, ours: GamePlayer[], theirs: GamePlayer[] | null, baseWin: number, starOut: string | null): GameReason[] {
  const opp = TEAMS[game.opponent_id]?.city ?? game.opponent_id;
  const reasons: GameReason[] = [];
  const us = teamLine(ours);

  // 1. Our own losses: the stat we lose most to injuries, against the others.
  const raw = (k: Stat, w: (p: GamePlayer) => number) => ours.reduce((a, p) => a + (p.prediction ? w(p) * p.prediction[k] : 0), 0);
  const lost = Object.fromEntries(STATS.map((s) => [s, raw(s, () => 1) ? 1 - raw(s, (p) => p.availability) / raw(s, () => 1) : 0])) as Record<Stat, number>;
  const meanLost = (lost.points + lost.rebounds + lost.assists) / 3;
  const worst = STATS.slice().sort((a, b) => lost[b] - lost[a])[0]!;
  if (lost[worst] - meanLost > 0.03) {
    const names = ours
      .filter((p) => p.prediction && p.availability < 0.5)
      .sort((a, b) => (b.prediction?.[worst] ?? 0) - (a.prediction?.[worst] ?? 0))
      .slice(0, 2)
      .map((p) => lastName(p.name));
    reasons.push({
      need: worst,
      title: `We lose ${Math.round(lost[worst] * 100)}% of our ${worst}`,
      detail: `${names.join(" and ")} ${names.length > 1 ? "are" : "is"} unlikely to play. The plan asks the rest for more ${worst}.`,
      judgment: Math.round(clamp(2 + (lost[worst] - meanLost) * 30, 2, 5)),
    });
  }

  // 2. The matchup: their predicted line against ours (only where the opponent players are known).
  if (theirs) {
    const them = teamLine(theirs).expected;
    const bigs = (ps: GamePlayer[]) => ps.filter((p) => p.position === "C" && p.availability >= 0.5).length;
    if (them.rebounds > us.expected.rebounds * 1.03 || bigs(theirs) > bigs(ours)) {
      reasons.push({
        need: "rebounds",
        title: "Height mismatch on the glass",
        detail: `${opp} are predicted ${r1(them.rebounds)} rebounds against our ${r1(us.expected.rebounds)}, with ${bigs(theirs)} centres likely to play against our ${bigs(ours)}.`,
        judgment: Math.round(clamp(2 + (them.rebounds / us.expected.rebounds - 1) * 25, 2, 5)),
      });
    }
    if (them.assists > us.expected.assists * 1.05) {
      reasons.push({
        need: "assists",
        title: `${opp} move the ball better`,
        detail: `${r1(them.assists)} predicted assists against our ${r1(us.expected.assists)}. More passing keeps up.`,
        judgment: Math.round(clamp(2 + (them.assists / us.expected.assists - 1) * 20, 2, 4)),
      });
    }
  }

  // 3. Their best player is out: press the edge with scoring.
  if (starOut) {
    reasons.push({ need: "points", title: "Their key players are out", detail: `${starOut}. Make a statement: push the pace and the scoring.`, judgment: 3 });
  }

  // 4. Underdog: a low win chance needs points, not a slow game.
  if (baseWin < 0.4) {
    reasons.push({ need: "points", title: `Underdog at ${Math.round(baseWin * 100)}%`, detail: "The win model gives us less than 40%. Chase points to swing the game.", judgment: 2 });
  }
  return reasons;
}

// Each reason multiplies the judgments of the pairs that hold its stat. Products of one factor per stat
// give a consistent matrix (CR 0) unless the 1/9 to 9 clip bites.
function pairsFor(reasons: GameReason[]) {
  const factor: Record<Stat, number> = { points: 1, rebounds: 1, assists: 1 };
  for (const r of reasons) factor[r.need] *= r.judgment;
  const pairs: [Stat, Stat][] = [["points", "rebounds"], ["points", "assists"], ["rebounds", "assists"]];
  return pairs.map(([a, b]) => ({ a, b, value: clamp(factor[a] / factor[b], 1 / 9, 9) }));
}

// Everything the scores need that does not depend on the coach's choices.
function context(game: SeasonGame) {
  const ours = gamePlayers(game, "us").players;
  const theirs = isDemoGame(game.game_id) ? gamePlayers(game, "them").players : null;
  const win = winChance(game);
  const starDriver = win.drivers.find((d) => d.feature === "missing_production_opponent" && d.points > 1);
  const reasons = reasonsFor(game, ours, theirs, win.win_probability, starDriver ? starDriver.label : null);
  const pairs = pairsFor(reasons);
  const priorities = { ...ahp({ pairs }), name: "matchup" };
  const pool = poolFrom(ours);
  const outLocks = Object.fromEntries(ours.filter((p) => p.status === "Out").map((p) => [p.player_id, "out" as const]));
  const balanced = solve({ pool, locks: outLocks, profile: "balanced", rho: RHO, threshold: 0.5 });
  const ref = balanced.plan ? planValue(pool, balanced.plan, priorities.weights, RHO) : 0;
  const logit = Math.log(win.win_probability / (1 - win.win_probability));
  return { ours, theirs, win, reasons, pairs, priorities, pool, outLocks, ref, logit };
}

type Context = ReturnType<typeof context>;

function score(ctx: Context, request: PlanRequest): PlanScore {
  const result = solve({ ...request, pool: ctx.pool, rho: RHO, threshold: 0.5 });
  if (!result.plan) return { request, result, production_change: 0, margin_change: 0, win_probability: null };
  const fit = ctx.ref ? planValue(ctx.pool, result.plan, ctx.priorities.weights, RHO) / ctx.ref - 1 : 0;
  const push = PLAN_EDGE * fit;
  return {
    request,
    result,
    production_change: Math.round(fit * ctx.ref * 100) / 100,
    margin_change: Math.round(push * POINTS_PER_LOG_ODDS * 100) / 100,
    win_probability: Math.round(sigmoid(ctx.logit + push) * 1000) / 1000,
  };
}

export function scorePlan(game: SeasonGame, request: PlanRequest): PlanScore {
  return score(context(game), request);
}

export function gameRead(game: SeasonGame): GameRead {
  const ctx = context(game);
  const request = (profile: PlanRequest["profile"]) => ({ locks: ctx.outLocks, profile, max_rotation: LIMITS.max_rotation, caps: {} });
  const us = teamLine(ctx.ours).expected;
  return {
    game_id: game.game_id,
    win: ctx.win,
    availability: {
      likely: ctx.ours.filter((p) => p.prediction && p.availability >= 0.5).length,
      listed: ctx.ours.length,
      out: ctx.ours.filter((p) => p.availability < 0.5).map((p) => p.name),
    },
    team_line: { us: roundLine(us), them: ctx.theirs ? roundLine(teamLine(ctx.theirs).expected) : null },
    reasons: ctx.reasons,
    pairs: ctx.pairs,
    priorities: ctx.priorities,
    options: [
      { name: "matchup" as const, score: score(ctx, request(ctx.priorities.weights)) },
      ...(["balanced", "scoring", "rebounding", "playmaking"] as ProfileName[]).map((name) => ({ name, score: score(ctx, request(name)) })),
    ],
    smallest_rotation: smallestRotation(ctx.pool, ctx.outLocks),
    production_weight: ctx.ref ? (PLAN_EDGE * POINTS_PER_LOG_ODDS) / ctx.ref : 0,
  };
}

const roundLine = (l: StatLine): StatLine => ({ points: r1(l.points), rebounds: r1(l.rebounds), assists: r1(l.assists) });
