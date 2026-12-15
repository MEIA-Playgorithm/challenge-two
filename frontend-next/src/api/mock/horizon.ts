// Horizon plan: the next games planned together (docs/HORIZON_PLANNING.md, element 6).
// Each player has one minute budget across the games, a smaller one over a back-to-back, and the
// coach sets a win goal (win at least k of n). The planner searches how to split every budget over the
// games and keeps the split with the highest chance of the goal; the expected wins break ties.
// Game 1 is the coach's own plan from the hub (locks, priorities, rotation size) and its win chance
// starts from the hub's; later games start from the win model as of the next game (no result after the
// replay point) with rest from the published schedule. Within a split, each game is solved by the
// greedy minutes solver (exact for one game). Two simple rules are scored the same way as baselines.
import type { GamePlan, HorizonGame, HorizonPlan, HorizonRequest, HorizonStrategy, Locks, Profile } from "../types";
import { GAMES, daysBetween } from "./facts";
import { LIMITS, type PoolPlayer, planValue, poolFrom, profileWeights, solve } from "./plan";
import { PLAN_EDGE, scorePlan } from "./gameplan";
import { SIGMA, gamePlayers, winChance } from "./predict";

const PER_GAME = 32; // budget per player per game: 96 over 3 games, as in the horizon planner script
const B2B_BUDGET = 64; // minutes per player over the 2 nights of a back-to-back
const LOAD_AGE = 33;
const RHO = 0.04;
const STEP = 8; // the search splits each budget in steps of 8 minutes

const sigmoid = (x: number) => 1 / (1 + Math.exp(-x));
const logit = (p: number) => Math.log(p / (1 - p));
const floor4 = (m: number) => Math.max(0, Math.floor(m / LIMITS.step) * LIMITS.step);
const r3 = (x: number) => Math.round(x * 1000) / 1000;

// Chance of at least `target` wins: the convolution of independent games.
export function atLeast(chances: number[], target: number) {
  let dist = [1];
  for (const p of chances) dist = [...dist, 0].map((_, k) => (dist[k] ?? 0) * (1 - p) + (dist[k - 1] ?? 0) * p);
  return dist.slice(target).reduce((a, b) => a + b, 0);
}

// The same, with one shared shift of team strength (normal, sigma 0.35 log odds) as the season
// simulation: a hot or cold week moves every game together. 9-point Gauss-Hermite quadrature.
const GH = [
  [-4.512745863, 2.23458e-5],
  [-3.20542900, 2.78914e-3],
  [-2.07684798, 4.99164e-2],
  [-1.02325566, 2.44097503e-1],
  [0, 4.06349206e-1],
  [1.02325566, 2.44097503e-1],
  [2.07684798, 4.99164e-2],
  [3.205429, 2.78914e-3],
  [4.512745863, 2.23458e-5],
] as const;
export function atLeastShared(chances: number[], target: number) {
  return GH.reduce((a, [z, w]) => a + w * atLeast(chances.map((p) => sigmoid(logit(p) + SIGMA * z)), target), 0);
}

type Ctx = {
  games: HorizonGame[];
  pool: PoolPlayer[];
  locks: Locks[];
  loadManaged: Set<string>;
  first: { profile: Profile; max_rotation: number; base: number }; // game 1: the coach's plan and its win chance
  memo: Map<string, GamePlan | null>; // the same caps and fatigue give the same plan
  budget: number;
};

// Plays one game with minute caps. The win chance gets the same push as the hub: the value lost to the
// caps against the same plan without caps, at 1 log odds per 25% of value.
function playGame(ctx: Ctx, g: number, caps: Map<string, number>, playedLastNight: Set<string>) {
  const tired = (p: PoolPlayer) => (g === 0 ? p.tired : playedLastNight.has(p.id));
  const pool = ctx.pool.map((p) => ({ ...p, tired: tired(p) }));
  const profile = g === 0 ? ctx.first.profile : "balanced";
  const input = { locks: ctx.locks[g]!, profile, rho: RHO, threshold: 0.5, seeds: 1 as const, max_rotation: g === 0 ? ctx.first.max_rotation : undefined, solver: "greedy" as const };
  const tiredKey = `${g}|${pool.filter((p) => p.tired).map((p) => p.id).join(",")}`;
  const capKey = `${tiredKey}|${[...caps].map(([id, c]) => `${id}:${c}`).join(",")}`;
  const memo = (k: string, make: () => GamePlan | null) => (ctx.memo.has(k) ? ctx.memo.get(k)! : (ctx.memo.set(k, make()), ctx.memo.get(k)!));
  const capped = memo(capKey, () => solve({ ...input, pool: pool.map((p) => ({ ...p, max: caps.get(p.id) })) }, false).plan);
  const free = memo(tiredKey, () => solve({ ...input, pool }, false).plan); // same fatigue, no budget
  const w = profileWeights(profile);
  const value = capped ? planValue(pool, capped, w, RHO) : 0;
  const full = free ? planValue(pool, free, w, RHO) : 0;
  const push = full ? PLAN_EDGE * (value / full - 1) : 0;
  const start = g === 0 ? ctx.first.base : ctx.games[g]!.win_chance;
  return { minutes: capped?.minutes ?? [], win_probability: capped ? r3(sigmoid(logit(start) + push)) : 0.001 };
}

// shares[g]: the part of each player's budget game g may use (in steps of 8 minutes), or null for no
// budget split (game by game). restNight: for a back-to-back, the night a load-managed player sits.
function run(ctx: Ctx, name: HorizonStrategy["name"], target: number, shares: number[] | null, restNight: (g: number) => boolean) {
  const n = ctx.games.length;
  const used = new Map<string, number[]>(ctx.pool.map((p) => [p.id, Array(n).fill(0)]));
  const results: ReturnType<typeof playGame>[] = [];
  for (let g = 0; g < n; g++) {
    const game = ctx.games[g]!;
    const caps = new Map<string, number>();
    for (const p of ctx.pool) {
      const past = used.get(p.id)!;
      const spent = past.reduce((a, b) => a + b, 0);
      let cap = ctx.budget - spent;
      if (shares) cap = Math.min(cap, shares.slice(0, g + 1).reduce((a, b) => a + b, 0) - spent);
      if (game.back_to_back) cap = Math.min(cap, B2B_BUDGET - (past[g - 1] ?? 0));
      if (ctx.loadManaged.has(p.id)) {
        const pair = game.back_to_back || ctx.games[g + 1]?.back_to_back;
        if (pair && restNight(g)) cap = 0; // he plays one night of a back-to-back only
        if (game.back_to_back && (past[g - 1] ?? 0) > 0) cap = 0;
      }
      caps.set(p.id, floor4(cap));
    }
    const lastNight = new Set(game.back_to_back ? ctx.pool.filter((p) => (used.get(p.id)![g - 1] ?? 0) > 0).map((p) => p.id) : []);
    const r = playGame(ctx, g, caps, lastNight);
    for (const m of r.minutes) used.get(m.player_id)![g] = m.minutes;
    results.push(r);
  }
  const chances = results.map((r) => r.win_probability);
  const strategy: HorizonStrategy = {
    name,
    games: results.map((r, g) => ({
      game_id: ctx.games[g]!.game_id,
      win_probability: r.win_probability,
      minutes: r.minutes,
      resting: ctx.pool.filter((p) => p.hasPrediction && !ctx.locks[g]![p.id] && !r.minutes.some((m) => m.player_id === p.id) && p.minutes >= 20).map((p) => p.id),
    })),
    expected_wins: r3(chances.reduce((a, b) => a + b, 0)),
    target_probability: r3(atLeastShared(chances, target)),
    independent_probability: r3(atLeast(chances, target)),
    shares,
  };
  return strategy;
}

const better = (a: HorizonStrategy, b: HorizonStrategy) =>
  a.target_probability > b.target_probability + 1e-9 || (Math.abs(a.target_probability - b.target_probability) <= 1e-9 && a.expected_wins > b.expected_wins);

// Every split of the budget over n games in steps of 8, each game between 16 and 48 minutes.
function splits(n: number): number[][] {
  const units = (PER_GAME * n) / STEP;
  const out: number[][] = [];
  const go = (acc: number[], left: number) => {
    if (acc.length === n - 1) {
      if (left >= 2 && left <= 6) out.push([...acc, left].map((u) => u * STEP));
      return;
    }
    for (let u = 2; u <= Math.min(6, left); u++) go([...acc, u], left - u);
  };
  if (n === 1) return [[LIMITS.max_player]];
  go([], units);
  return out;
}

export function horizon(gameId: string, req: HorizonRequest): HorizonPlan {
  const start = GAMES.findIndex((g) => g.game_id === gameId);
  if (start < 0) throw { status: 404, detail: `Unknown game ${gameId}` };
  const n = Math.max(1, Math.min(req.games, 5));
  const fixtures = GAMES.slice(start, start + n);
  const target = Math.min(req.target, fixtures.length);
  if (target < 0) throw { status: 422, detail: `The goal must be 0 to ${fixtures.length} wins.` };
  const first = fixtures[0]!;
  const games: HorizonGame[] = fixtures.map((g, i) => {
    // Later games: ratings frozen at the next game, rest from the schedule, no injury report.
    const p = i === 0 ? winChance(g).win_probability : winChance(g, false, first.date).win_probability;
    return {
      game_id: g.game_id,
      date: g.date,
      opponent_id: g.opponent_id,
      home: g.home,
      back_to_back: i > 0 && daysBetween(fixtures[i - 1]!.date, g.date) === 1,
      win_chance: p,
      weight: r3(4 * p * (1 - p) + 0.5),
      swing: 0,
    };
  });
  // One roster for the horizon, as of the next game: a player listed Out stays out, nobody new gets hurt.
  const players = gamePlayers(first, "us").players;
  const pool = poolFrom(players);
  const out = Object.fromEntries(players.filter((p) => p.status === "Out").map((p) => [p.player_id, "out" as const]));
  const locks = games.map((_, i) => (i === 0 ? { ...out, ...req.locks } : out));
  // Load management is a rule about the player (age), not about one tired night.
  const loadManaged = new Map<string, string>();
  for (const p of players) if (p.prediction && p.status !== "Out" && (p.age ?? 0) >= LOAD_AGE) loadManaged.set(p.player_id, `age ${p.age}`);
  const hub = scorePlan(first, { locks: req.locks, profile: req.profile, max_rotation: req.max_rotation });
  const ctx: Ctx = {
    games,
    pool,
    locks,
    loadManaged: new Set(loadManaged.keys()),
    first: { profile: req.profile, max_rotation: req.max_rotation, base: hub.win_probability ?? games[0]!.win_chance },
    memo: new Map(),
    budget: fixtures.length > 1 ? PER_GAME * fixtures.length : LIMITS.max_player, // one game left: no budget
  };
  // The night a load-managed player rests: the one that matters less for the goal.
  const lighter = (g: number) => {
    const pair = games[g]!.back_to_back ? [g - 1, g] : [g, g + 1];
    const [a, b] = pair as [number, number];
    if (!games[a] || !games[b]) return false;
    return g === (games[a]!.weight <= games[b]!.weight ? a : b);
  };
  const candidates = splits(fixtures.length);
  // Which night a load-managed player rests matters only with a back-to-back and such a player.
  const restChoices = games.some((g) => g.back_to_back) && loadManaged.size ? [lighter, (g: number) => !lighter(g)] : [lighter];
  const searched = candidates.flatMap((shares) => restChoices.map((rest) => run(ctx, "goal_search", target, shares, rest)));
  const weightSum = games.reduce((a, g) => a + g.weight, 0);
  const weighted = run(ctx, "weighted", target, games.map((g) => Math.round((ctx.budget * g.weight) / weightSum)), lighter);
  const gameByGame = run(ctx, "game_by_game", target, null, () => false);
  const best = [...searched, weighted, gameByGame].reduce((a, b) => (better(b, a) ? b : a));
  const strategies = [{ ...best, name: "goal_search" as const }, weighted, gameByGame];
  // How much each game moves the goal: P(goal | win it) - P(goal | lose it), with the best plan's chances.
  const chances = best.games.map((g) => g.win_probability);
  games.forEach((g, i) => {
    const others = chances.filter((_, k) => k !== i);
    g.swing = r3(atLeastShared(others, target - 1) - atLeastShared(others, target)); // same shared shift as the goal
  });
  return {
    games,
    players: players.filter((p) => p.prediction && p.status !== "Out").map((p) => ({ player_id: p.player_id, name: p.name, load_managed: loadManaged.get(p.player_id) ?? null })),
    budget: ctx.budget,
    back_to_back_budget: B2B_BUDGET,
    target,
    strategies,
    best: 0,
    searched: searched.length,
    sigma: SIGMA,
  };
}
