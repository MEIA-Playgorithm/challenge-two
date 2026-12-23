// Mock plan of the next games (docs/NEXT_GAMES.md): a search over the effort sequences that respect the
// budget and back-to-back rules. It stands in for the MDP: its policy does not depend on the results.
// Game 1 is the coach's own plan from the hub; later games start from the win model as of the next game
// (no result after the replay point) with rest from the schedule. Each game is solved by the greedy solver.
import type { Effort, HorizonGame, HorizonPlan, HorizonRequest, HorizonStrategy, Locks, Profile } from "../index";
import { GAMES, daysBetween } from "./facts";
import { LIMITS, type PoolPlayer, planValue, poolFrom, profileWeights, solve } from "./plan";
import { PLAN_EDGE, scorePlan } from "./gameplan";
import { gamePlayers, winChance } from "./predict";

const PER_GAME = 32; // budget per player per game
const B2B_BUDGET = 64; // minutes per player over the 2 nights of a back-to-back
const LOAD_AGE = 33;
const RHO = 0.04;
const EFFORTS: Effort[] = ["light", "normal", "push"];
const MINUTES: Record<Effort, number> = { light: 28, normal: 32, push: 36 };

const sigmoid = (x: number) => 1 / (1 + Math.exp(-x));
const logit = (p: number) => Math.log(p / (1 - p));
const r3 = (x: number) => Math.round(x * 1000) / 1000;

// Chance of at least `target` wins: the convolution of independent games.
export function atLeast(chances: number[], target: number) {
  let dist = [1];
  for (const p of chances) dist = [...dist, 0].map((_, k) => (dist[k] ?? 0) * (1 - p) + (dist[k - 1] ?? 0) * p);
  return dist.slice(target).reduce((a, b) => a + b, 0);
}

type Ctx = {
  games: HorizonGame[];
  pool: PoolPlayer[];
  locks: Locks[];
  loadManaged: Set<string>;
  first: { profile: Profile; max_rotation: number; base: number }; // game 1: the coach's plan and its win chance
};

// Plays one game with an effort. The win chance gets the same push as the hub: the value lost to the
// cap against the same plan without it, at 1 log odds per 25% of value.
function playGame(ctx: Ctx, g: number, effort: Effort) {
  const game = ctx.games[g]!;
  const pool = ctx.pool.map((p) => ({ ...p, tired: g === 0 ? p.tired : game.back_to_back }));
  const profile = g === 0 ? ctx.first.profile : "balanced";
  const input = { locks: ctx.locks[g]!, profile, rho: RHO, threshold: 0.5, max_rotation: g === 0 ? ctx.first.max_rotation : 10, solver: "greedy" as const };
  const capped = solve({ ...input, pool: pool.map((p) => ({ ...p, max: game.back_to_back && ctx.loadManaged.has(p.id) ? 0 : MINUTES[effort] })) }).plan;
  const free = solve({ ...input, pool }).plan;
  const w = profileWeights(profile);
  const value = capped ? planValue(pool, capped, w, RHO) : 0;
  const full = free ? planValue(pool, free, w, RHO) : 0;
  const push = full ? PLAN_EDGE * (value / full - 1) : 0;
  const start = g === 0 ? ctx.first.base : game.win_chance;
  return { minutes: capped?.minutes ?? [], win_probability: capped ? r3(sigmoid(logit(start) + push)) : null };
}

// Every effort sequence inside the 2 rules, from the lightest to the hardest of the first game.
function sequences(games: HorizonGame[]): Effort[][] {
  let out: Effort[][] = [[]];
  for (let g = 0; g < games.length; g++) out = out.flatMap((s) => EFFORTS.map((e) => [...s, e]));
  if (games.length === 1) return out;
  return out.filter(
    (s) =>
      s.reduce((a, e) => a + MINUTES[e], 0) <= PER_GAME * games.length &&
      s.every((e, g) => !games[g]!.back_to_back || g === 0 || MINUTES[s[g - 1]!] + MINUTES[e] <= B2B_BUDGET),
  );
}

export function horizon(gameId: string, req: HorizonRequest): HorizonPlan {
  const start = GAMES.findIndex((g) => g.game_id === gameId);
  if (start < 0) throw { status: 404, detail: `Unknown game ${gameId}` };
  const fixtures = GAMES.slice(start, start + Math.max(1, Math.min(req.games, 5)));
  const target = req.target;
  if (target < 0 || target > fixtures.length) throw { status: 422, detail: `The goal must be 0 to ${fixtures.length} wins.` };
  const first = fixtures[0]!;
  const games: HorizonGame[] = fixtures.map((g, i) => ({
    game_id: g.game_id,
    date: g.date,
    opponent_id: g.opponent_id,
    home: g.home,
    back_to_back: i > 0 && daysBetween(fixtures[i - 1]!.date, g.date) === 1,
    // Later games: ratings frozen at the next game, rest from the schedule, no injury report.
    win_chance: i === 0 ? winChance(g).win_probability : winChance(g, false, first.date).win_probability,
    effort_chances: { light: null, normal: null, push: null },
    swing: 0,
  }));
  // One roster for the horizon, as of the next game: a player listed Out stays out, nobody new gets hurt.
  const players = gamePlayers(first, "us").players;
  const pool = poolFrom(players);
  const out = Object.fromEntries(players.filter((p) => p.status === "Out").map((p) => [p.player_id, "out" as const]));
  const loadManaged = new Map<string, string>();
  for (const p of players) if (p.prediction && p.status !== "Out" && (p.age ?? 0) >= LOAD_AGE) loadManaged.set(p.player_id, `age ${p.age}`);
  const hub = scorePlan(first, { locks: req.locks, profile: req.profile, max_rotation: req.max_rotation, caps: {} });
  const ctx: Ctx = {
    games,
    pool,
    locks: games.map((_, i) => (i === 0 ? { ...out, ...req.locks } : out)),
    loadManaged: new Set(loadManaged.keys()),
    first: { profile: req.profile, max_rotation: req.max_rotation, base: hub.win_probability ?? games[0]!.win_chance },
  };
  const played = games.map((game, g) => {
    const byEffort = { light: playGame(ctx, g, "light"), normal: playGame(ctx, g, "normal"), push: playGame(ctx, g, "push") };
    game.effort_chances = { light: byEffort.light.win_probability, normal: byEffort.normal.win_probability, push: byEffort.push.win_probability };
    return byEffort;
  });
  const chances = (s: Effort[]) => s.map((e, g) => played[g]![e].win_probability ?? 0.001);
  const allowed = sequences(games);
  // The first one wins a tie, so no strategy asks for more effort than it needs.
  const bestBy = (score: (s: Effort[]) => number) => allowed.reduce((a, b) => (score(b) > score(a) + 1e-9 ? b : a));
  const mdp = bestBy((s) => atLeast(chances(s), target));
  const policy = games.flatMap((game, g) => Array.from({ length: g + 1 }, (_, wins) => ({ game_id: game.game_id, wins, effort: mdp[g]! })));
  const resting = pool.filter((p) => ctx.loadManaged.has(p.id) && p.minutes >= 20).map((p) => p.id);
  const strategy = (name: HorizonStrategy["name"], s: Effort[]): HorizonStrategy => ({
    name,
    games: s.map((effort, g) => ({
      game_id: games[g]!.game_id,
      effort,
      win_probability: chances(s)[g]!,
      minutes: played[g]![effort].minutes,
      resting: games[g]!.back_to_back ? resting : [],
    })),
    expected_wins: r3(chances(s).reduce((a, b) => a + b, 0)),
    target_probability: r3(atLeast(chances(s), target)),
    policy: name === "mdp" ? policy : [],
  });
  // How much each game moves the goal: P(goal | win it) - P(goal | lose it), with the MDP efforts.
  games.forEach((g, i) => {
    const others = chances(mdp).filter((_, k) => k !== i);
    g.swing = r3(atLeast(others, target - 1) - atLeast(others, target));
  });
  return {
    games,
    players: players.filter((p) => p.prediction && p.status !== "Out").map((p) => ({ player_id: p.player_id, name: p.name, load_managed: loadManaged.get(p.player_id) ?? null })),
    budget: games.length > 1 ? PER_GAME * games.length : LIMITS.max_player, // one game left: no limit
    back_to_back_budget: B2B_BUDGET,
    target,
    strategies: [strategy("mdp", mdp), strategy("closest_game", bestBy((s) => -Math.min(...chances(s).map((p) => Math.abs(p - 0.5))))), strategy("game_by_game", allowed[allowed.length - 1]!)],
    states: policy.length,
  };
}
