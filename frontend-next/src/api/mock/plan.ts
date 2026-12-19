// The decisions: AHP weights and the game plan. The plan runs the same genetic algorithm as the
// decisions service, with the same items, options, limits and settings, in the browser. A greedy
// allocation (a heuristic over the 30 best starting fives) warm-starts the GA and checks it.
// The substitution order (the exact MDP of the backend) lives in ./mdp.
import type {
  AhpRequest,
  GamePlan,
  GamePlayer,
  Lock,
  Locks,
  PlanLimits,
  PlanPlayer,
  PlanResult,
  Priorities,
  Profile,
  ProfileName,
  Stat,
  Weights,
} from "../types";
import { mulberry32 } from "./rng";
import { LEAGUE_RATE } from "./predict";

export const PROFILES: Record<ProfileName, Weights> = {
  scoring: { points: 0.54, rebounds: 0.16, assists: 0.3 },
  rebounding: { points: 0.2, rebounds: 0.6, assists: 0.2 },
  balanced: { points: 1 / 3, rebounds: 1 / 3, assists: 1 / 3 },
  playmaking: { points: 0.2, rebounds: 0.2, assists: 0.6 },
};

export function profileWeights(profile: Profile): Weights {
  return typeof profile === "string" ? PROFILES[profile] : profile;
}

export function profilesList(): Priorities[] {
  return (Object.keys(PROFILES) as ProfileName[]).map((name) => ({ name, weights: PROFILES[name], cr: 0, consistent: true }));
}

const STATS: Stat[] = ["points", "rebounds", "assists"];

export function ahp(req: AhpRequest): Priorities {
  const m = STATS.map(() => STATS.map(() => 1));
  for (const { a, b, value } of req.pairs) {
    const i = STATS.indexOf(a);
    const j = STATS.indexOf(b);
    if (i < 0 || j < 0 || i === j || !(value >= 1 / 9 - 1e-9 && value <= 9 + 1e-9)) {
      throw { status: 422, detail: `Invalid pair ${a} against ${b} with value ${value}. Values go from 1/9 to 9.` };
    }
    m[i]![j] = value;
    m[j]![i] = 1 / value;
  }
  const colSums = STATS.map((_, j) => m.reduce((s, row) => s + (row[j] ?? 0), 0));
  const w = m.map((row) => row.reduce((s, x, j) => s + x / (colSums[j] ?? 1), 0) / STATS.length);
  const aw = m.map((row) => row.reduce((s, x, j) => s + x * (w[j] ?? 0), 0));
  const lambda = aw.reduce((s, x, i) => s + x / (w[i] ?? 1), 0) / STATS.length;
  const ci = (lambda - STATS.length) / (STATS.length - 1);
  const cr = Math.max(0, ci / 0.58);
  return {
    name: "custom",
    weights: { points: w[0] ?? 0, rebounds: w[1] ?? 0, assists: w[2] ?? 0 },
    cr: Math.round(cr * 1000) / 1000,
    consistent: cr < 0.1,
  };
}

export type PoolPlayer = {
  id: string;
  name: string;
  position: string;
  status: string | null;
  availability: number;
  tired: boolean;
  minutes: number;
  points: number;
  rebounds: number;
  assists: number;
  hasPrediction: boolean;
  max?: number; // a minute cap from outside this game, for example the 3-game horizon budget
};

export function poolFrom(players: GamePlayer[]): PoolPlayer[] {
  return players.map((p) => ({
    id: p.player_id,
    name: p.name,
    position: p.position,
    status: p.status,
    availability: p.availability,
    tired: (p.days_since_last_game ?? 9) <= 1 || p.fatigue >= 1,
    minutes: p.minutes_prediction?.value ?? 0,
    points: p.prediction?.points ?? 0,
    rebounds: p.prediction?.rebounds ?? 0,
    assists: p.prediction?.assists ?? 0,
    hasPrediction: p.prediction !== null,
  }));
}

export const LIMITS: PlanLimits = {
  total: 240,
  min_player: 8,
  max_player: 36,
  min_rotation: 5, // only the court; the minute caps decide how many really play
  max_rotation: 12, // the largest NBA rotation
  max_tired: 28,
  min_starter: 20,
  step: 4,
};

const BLOCKS = LIMITS.total / LIMITS.step;

export function vpm(p: PoolPlayer, w: Weights): number {
  if (!p.hasPrediction || p.minutes <= 0) return 0;
  const rate = (k: Stat) => p[k] / p.minutes / LEAGUE_RATE[k];
  return (w.points * rate("points") + w.rebounds * rate("rebounds") + w.assists * rate("assists")) * p.availability;
}

const fitFor = (p: PoolPlayer, slot: string) => (p.position.includes(slot) ? 1 : 0.8);

function playerValue(v: number, fit: number, minutes: number, rho: number) {
  let total = 0;
  for (let k = 0; k < minutes / LIMITS.step; k++) total += v * fit * LIMITS.step * (1 - rho) ** k;
  return total;
}

type Ctx = { pool: PoolPlayer[]; v: Map<string, number>; rho: number };

function objective(ctx: Ctx, starters: { player_id: string; slot: string }[], minutes: Map<string, number>) {
  let total = 0;
  for (const [id, m] of minutes) {
    const p = ctx.pool.find((x) => x.id === id);
    if (!p || m === 0) continue;
    const s = starters.find((x) => x.player_id === id);
    total += playerValue(ctx.v.get(id) ?? 0, s ? fitFor(p, s.slot) : 1, m, ctx.rho);
  }
  return total;
}

// Value of a finished plan under other weights: the game read scores every plan with the matchup needs.
export function planValue(pool: PoolPlayer[], plan: GamePlan, weights: Weights, rho: number) {
  const ctx: Ctx = { pool, v: new Map(pool.map((p) => [p.id, vpm(p, weights)])), rho };
  return objective(ctx, plan.starters, new Map(plan.minutes.map((m) => [m.player_id, m.minutes])));
}

// Candidate starting fives: the best slot assignment of each 5-player set, ranked by value per minute.
// The greedy check scores the top ones with the full plan.
function starterOptions(ctx: Ctx, candidates: PoolPlayer[], forced: PoolPlayer[], keep = 30) {
  const pool = [...new Set([...forced, ...candidates.slice(0, 12)])];
  const options: { score: number; starters: { player_id: string; slot: string }[] }[] = [];
  const pick = (start: number, chosen: PoolPlayer[]) => {
    if (chosen.length === 5) {
      if (!forced.every((f) => chosen.includes(f))) return;
      // Best slots: try each player at C and each pair at G (30 assignments, not 120 orders).
      let best: { score: number; starters: { player_id: string; slot: string }[] } | null = null;
      const v = (p: PoolPlayer, slot: string) => (ctx.v.get(p.id) ?? 0) * fitFor(p, slot);
      for (const c of chosen) {
        const rest = chosen.filter((x) => x !== c);
        for (let i = 0; i < 4; i++)
          for (let j = i + 1; j < 4; j++) {
            const guards = [rest[i]!, rest[j]!];
            const forwards = rest.filter((x) => !guards.includes(x));
            const score = v(c, "C") + guards.reduce((a, p) => a + v(p, "G"), 0) + forwards.reduce((a, p) => a + v(p, "F"), 0);
            if (!best || score > best.score)
              best = { score, starters: [...guards.map((p) => ({ player_id: p.id, slot: "G" })), ...forwards.map((p) => ({ player_id: p.id, slot: "F" })), { player_id: c.id, slot: "C" }] };
          }
      }
      if (best) options.push(best);
      return;
    }
    for (let i = start; i < pool.length; i++) pick(i + 1, [...chosen, pool[i]!]);
  };
  pick(0, []);
  return options.sort((a, b) => b.score - a.score).slice(0, keep).map((o) => o.starters);
}

// Mock assumption, not in the spec: a player plays at most 10 minutes over his predicted minutes.
// Without it a pure value objective gives a 17-minute backup centre 36 minutes.
export const OVER_PREDICTED = 10;

export function cap(p: PoolPlayer, starter = false) {
  const rule = p.tired ? LIMITS.max_tired : LIMITS.max_player;
  const role = Math.ceil((p.minutes + OVER_PREDICTED) / LIMITS.step) * LIMITS.step;
  const c = Math.max(starter ? LIMITS.min_starter : LIMITS.min_player, Math.min(rule, role));
  return p.max === undefined ? c : Math.min(c, Math.floor(p.max / LIMITS.step) * LIMITS.step);
}

// The fewest players whose minute caps can fill 240 minutes. The rotation slider starts there.
export function smallestRotation(pool: PoolPlayer[], locks: Locks) {
  const caps = pool
    .filter((p) => p.hasPrediction && locks[p.id] !== "out")
    .map((p) => cap(p, true))
    .filter((c) => c >= LIMITS.min_player)
    .sort((a, b) => b - a);
  let sum = 0;
  for (let k = 0; k < caps.length; k++) {
    sum += caps[k]!;
    if (k + 1 >= LIMITS.min_rotation && sum >= LIMITS.total) return k + 1;
  }
  return null;
}

// Greedy allocation of the 4-minute blocks by marginal value. Exact for this concave, separable value
// once the starters and the rotation are fixed. It is the second solver that checks the GA.
function allocate(ctx: Ctx, starters: { player_id: string; slot: string }[], rotation: PoolPlayer[]) {
  const minutes = new Map<string, number>();
  for (const p of rotation) minutes.set(p.id, starters.some((s) => s.player_id === p.id) ? LIMITS.min_starter : LIMITS.min_player);
  let used = [...minutes.values()].reduce((a, b) => a + b, 0);
  while (used < LIMITS.total) {
    let best: PoolPlayer | null = null;
    let bestGain = -Infinity;
    for (const p of rotation) {
      const m = minutes.get(p.id) ?? 0;
      const s = starters.find((x) => x.player_id === p.id);
      if (m + LIMITS.step > cap(p, !!s)) continue;
      const gain = (ctx.v.get(p.id) ?? 0) * (s ? fitFor(p, s.slot) : 1) * LIMITS.step * (1 - ctx.rho) ** (m / LIMITS.step);
      if (gain > bestGain) {
        bestGain = gain;
        best = p;
      }
    }
    if (!best) break;
    minutes.set(best.id, (minutes.get(best.id) ?? 0) + LIMITS.step);
    used += LIMITS.step;
  }
  return { minutes, feasible: used === LIMITS.total };
}

// The generic genetic algorithm of the decisions service (decisions/src/decisions.py), line for line:
// a chromosome holds 1 option index per item; fitness = value - penalty x distance outside the limits;
// tournament selection, uniform crossover, random-reset mutation and elitism. It knows no basketball.
export type GaOption = { name: string; value: number; uses: Record<string, number> };
export type GaItem = { name: string; options: GaOption[] };
export type GaLimit = { resource: string; lower: number | null; upper: number | null };
export type GaSettings = { population: number; generations: number; tournament: number; elites: number; mutation_rate: number; penalty: number; seed: number };
export type GaResult = { choices: Record<string, string>; objective: number; feasible: boolean; history: number[]; seconds: number };

// backend/config.yaml decision.genetic_algorithm
export const GA_SETTINGS: GaSettings = { population: 100, generations: 300, tournament: 3, elites: 2, mutation_rate: 0.05, penalty: 1000, seed: 42 };

// seeds: chromosomes put in the first population (a warm start), the rest is random as in the backend.
export function geneticAlgorithm(items: GaItem[], limits: GaLimit[], settings: GaSettings, seeds: number[][] = []): GaResult {
  const t0 = performance.now();
  const rand = mulberry32(settings.seed);
  const randrange = (n: number) => Math.floor(rand() * n);
  // the uses of each option as one number per limit, so the fitness is a few additions
  const uses = items.map((item) => item.options.map((o) => limits.map((l) => o.uses[l.resource] ?? 0)));
  const objective = (c: number[]) => c.reduce((s, g, i) => s + items[i]!.options[g]!.value, 0);
  const distance = (c: number[]) => {
    let d = 0;
    limits.forEach((l, k) => {
      const total = c.reduce((s, g, i) => s + uses[i]![g]![k]!, 0);
      if (l.lower !== null && total < l.lower) d += l.lower - total;
      if (l.upper !== null && total > l.upper) d += total - l.upper;
    });
    return d;
  };
  type Ind = { genes: number[]; fit: number };
  const ind = (genes: number[]): Ind => ({ genes, fit: objective(genes) - settings.penalty * distance(genes) });
  const tournament = (pop: Ind[]) => {
    let best: Ind | null = null;
    for (let k = 0; k < settings.tournament; k++) {
      const c = pop[randrange(pop.length)]!;
      if (!best || c.fit > best.fit) best = c;
    }
    return best!;
  };
  let population = Array.from({ length: settings.population }, (_, k) => ind(seeds[k] ?? items.map((it) => randrange(it.options.length))));
  const history = [Math.max(...population.map((x) => x.fit))];
  for (let g = 1; g < settings.generations; g++) {
    const ranked = [...population].sort((a, b) => b.fit - a.fit);
    population = ranked.slice(0, settings.elites);
    while (population.length < settings.population) {
      const a = tournament(ranked);
      const b = tournament(ranked);
      const genes = a.genes.map((x, i) => (rand() < 0.5 ? x : b.genes[i]!));
      items.forEach((it, i) => {
        if (rand() < settings.mutation_rate) genes[i] = randrange(it.options.length);
      });
      population.push(ind(genes));
    }
    history.push(Math.max(...population.map((x) => x.fit)));
  }
  const best = population.reduce((a, b) => (b.fit > a.fit ? b : a));
  return {
    choices: Object.fromEntries(items.map((it, i) => [it.name, it.options[best.genes[i]!]!.name])),
    objective: objective(best.genes),
    feasible: distance(best.genes) === 0,
    history: history.map((h) => Math.round(h * 100) / 100),
    seconds: (performance.now() - t0) / 1000,
  };
}

// Each player becomes an item with the options bench, play_<m> and start_<slot>_<m>, as in
// backend/src/ai/decision/plan_service.py. The value of an option is the plan value of those minutes.
function playerItem(p: PoolPlayer, lock: Lock | undefined, v: number, rho: number, canStart: boolean): GaItem {
  const bench: GaOption = { name: "bench", value: 0, uses: {} };
  if (lock === "out" || !p.hasPrediction) return { name: p.id, options: [bench] };
  const options: GaOption[] = lock === "starter" ? [] : [bench];
  if (lock !== "starter") {
    for (let m = LIMITS.min_player; m <= cap(p); m += LIMITS.step) options.push({ name: `play_${m}`, value: playerValue(v, 1, m, rho), uses: { minutes: m, players: 1 } });
  }
  if (canStart) {
    for (let m = LIMITS.min_starter; m <= cap(p, true); m += LIMITS.step)
      for (const slot of ["G", "F", "C"]) options.push({ name: `start_${slot}_${m}`, value: playerValue(v, fitFor(p, slot), m, rho), uses: { minutes: m, players: 1, [`start_${slot}`]: 1 } });
  }
  return { name: p.id, options: options.length ? options : [bench] };
}

const gaLimits = (maxRotation: number): GaLimit[] => [
  { resource: "minutes", lower: LIMITS.total, upper: LIMITS.total },
  { resource: "players", lower: LIMITS.min_rotation, upper: maxRotation },
  { resource: "start_G", lower: 2, upper: 2 },
  { resource: "start_F", lower: 2, upper: 2 },
  { resource: "start_C", lower: 1, upper: 1 },
];

// A plan as GA genes: the index of each player's option. null when an option is missing.
function encode(items: GaItem[], starters: { player_id: string; slot: string }[], minutes: Map<string, number>): number[] | null {
  const genes: number[] = [];
  for (const it of items) {
    const m = minutes.get(it.name);
    const slot = starters.find((s) => s.player_id === it.name)?.slot;
    const name = !m ? "bench" : slot ? `start_${slot}_${m}` : `play_${m}`;
    const k = it.options.findIndex((o) => o.name === name);
    if (k < 0) return null;
    genes.push(k);
  }
  return genes;
}

function readChoices(choices: Record<string, string>) {
  const starters: { player_id: string; slot: string }[] = [];
  const minutes = new Map<string, number>();
  for (const [id, name] of Object.entries(choices)) {
    const parts = name.split("_");
    if (parts[0] === "bench") continue;
    if (parts[0] === "start") starters.push({ player_id: id, slot: parts[1]! });
    minutes.set(id, Number(parts[parts.length - 1]));
  }
  const order = { G: 0, F: 1, C: 2 } as Record<string, number>;
  starters.sort((a, b) => (order[a.slot] ?? 0) - (order[b.slot] ?? 0));
  return { starters, minutes };
}

// The best plan the greedy solver finds over the top starting fives and every rotation size.
function greedyPlan(ctx: Ctx, eligible: PoolPlayer[], canStart: (p: PoolPlayer) => boolean, locks: Locks, maxRotation: number) {
  const forced = eligible.filter((p) => locks[p.id] === "starter");
  let best: { starters: { player_id: string; slot: string }[]; minutes: Map<string, number>; value: number } | null = null;
  for (const option of starterOptions(ctx, eligible.filter(canStart), forced)) {
    for (let size = LIMITS.min_rotation; size <= maxRotation; size++) {
      const bench = eligible.filter((p) => !option.some((s) => s.player_id === p.id)).slice(0, size - 5);
      const rotation = [...eligible.filter((p) => option.some((s) => s.player_id === p.id)), ...bench];
      const { minutes, feasible } = allocate(ctx, option, rotation);
      const value = objective(ctx, option, minutes);
      if (feasible && (!best || value > best.value)) best = { starters: option, minutes, value };
    }
  }
  return best;
}

// solver "greedy" skips the GA: the 3-game search scores many plans and only needs their value.
export type PlanInput = { pool: PoolPlayer[]; locks: Locks; profile: Profile; rho: number; threshold: number; seeds: 1 | 10; max_rotation?: number; caps?: Record<string, number>; solver?: "both" | "greedy" };

export function solve(input: PlanInput, withContingencies = true): PlanResult {
  const w = profileWeights(input.profile);
  const pool = input.caps ? input.pool.map((p) => (input.caps![p.id] === undefined ? p : { ...p, max: Math.min(p.max ?? Infinity, input.caps![p.id]!) })) : input.pool;
  const ctx: Ctx = { pool, v: new Map(pool.map((p) => [p.id, vpm(p, w)])), rho: input.rho };
  const fitsStart = (p: PoolPlayer) => (p.max ?? Infinity) >= LIMITS.min_starter;
  // Below 5 players at the availability threshold (the last game of a season, many resting), the most
  // likely players may start anyway, with a notice.
  const ready = pool.filter((p) => p.hasPrediction && input.locks[p.id] !== "out" && fitsStart(p) && (input.locks[p.id] === "starter" || p.availability >= input.threshold));
  let notice: string | null = null;
  let relaxed = new Set<string>();
  if (ready.length < 5) {
    const extra = pool
      .filter((p) => p.hasPrediction && input.locks[p.id] !== "out" && fitsStart(p) && !ready.includes(p) && p.availability > 0)
      .sort((a, b) => b.availability - a.availability)
      .slice(0, 5 - ready.length);
    relaxed = new Set(extra.map((p) => p.id));
    if (extra.length)
      notice = `Only ${ready.length} players are ${Math.round(input.threshold * 100)}% to play or more, so ${extra.map((p) => p.name).join(" and ")} may start too.`;
  }
  const canStart = (p: PoolPlayer) => input.locks[p.id] !== "out" && fitsStart(p) && (input.locks[p.id] === "starter" || p.availability >= input.threshold || relaxed.has(p.id));
  const players: PlanPlayer[] = pool
    .filter((p) => p.hasPrediction)
    .map((p) => ({
      player_id: p.id,
      name: p.name,
      position: p.position,
      production: Math.round((ctx.v.get(p.id) ?? 0) * p.minutes * 10) / 10,
      availability: p.availability,
      predicted_minutes: Math.round(p.minutes * 10) / 10,
      value_per_minute: Math.round((ctx.v.get(p.id) ?? 0) * 1000) / 1000,
      tired: p.tired,
      can_start: canStart(p),
    }));
  const empty = (lock_error: string): PlanResult => ({ lock_error, notice, players, plan: null, limits: LIMITS, seeds: null, contingencies: [], rule_plans: [], ga: null, greedy_value: null, solver: null });

  const starterLocks = Object.entries(input.locks).filter(([, l]) => l === "starter").map(([id]) => id);
  if (starterLocks.length > 5) return empty(`At most 5 players can be locked as Starter. ${starterLocks.length} are locked.`);
  const noPred = starterLocks.map((id) => pool.find((p) => p.id === id)).find((p) => p && !p.hasPrediction);
  if (noPred) return empty(`${noPred.name} has no prediction, so he cannot be locked as Starter.`);
  const eligible = pool
    .filter((p) => p.hasPrediction && input.locks[p.id] !== "out" && (p.max ?? Infinity) >= LIMITS.min_player)
    .sort((a, b) => (ctx.v.get(b.id) ?? 0) - (ctx.v.get(a.id) ?? 0) || a.id.localeCompare(b.id));
  if (eligible.length === 0) return empty("No player has an earlier game this season, so the models have nothing to plan with.");
  if (eligible.length < LIMITS.min_rotation) return empty(`Only ${eligible.length} players are available. A plan needs at least ${LIMITS.min_rotation}.`);
  const starterCandidates = eligible.filter(canStart);
  if (starterCandidates.length < 5) return empty(`Only ${starterCandidates.length} players are allowed to start. A plan needs 5.`);
  const maxRotation = Math.min(input.max_rotation ?? LIMITS.max_rotation, LIMITS.max_rotation, eligible.length);
  const smallest = smallestRotation(pool, input.locks);
  if (smallest === null || smallest > maxRotation) {
    const most = eligible.map((p) => cap(p, true)).sort((a, b) => b - a).slice(0, maxRotation).reduce((a, b) => a + b, 0);
    return empty(`No plan reaches 240 minutes with at most ${maxRotation} players: their minute caps add up to ${most}.${smallest ? ` It needs at least ${smallest} players.` : ""}`);
  }

  const items = eligible.map((p) => playerItem(p, input.locks[p.id], ctx.v.get(p.id) ?? 0, input.rho, canStart(p)));
  const greedy = greedyPlan(ctx, eligible, canStart, input.locks, maxRotation);
  // Warm start: the greedy plan is one chromosome of the first generation, so the GA starts from it
  // and can only improve on it. With a random start only, the GA of the backend settings ends 1-5% below.
  const warm = greedy ? encode(items, greedy.starters, greedy.minutes) : null;
  const run = (seed: number) => geneticAlgorithm(items, gaLimits(maxRotation), { ...GA_SETTINGS, seed }, warm ? [warm] : []);
  const ga = input.solver === "greedy" ? null : run(GA_SETTINGS.seed);
  // The plan is the better of the two solvers. Both are shown, so the gap of the GA stays visible.
  const useGa = !!ga?.feasible && (!greedy || ga.objective >= greedy.value - 1e-9);
  if (!useGa && !greedy) return empty(`No plan meets every limit: the genetic algorithm ran ${GA_SETTINGS.generations} generations and the greedy check found none. Free a lock or allow more players.`);
  const { starters, minutes } = useGa ? readChoices(ga!.choices) : { starters: greedy!.starters, minutes: greedy!.minutes };
  const value = Math.round((useGa ? ga!.objective : greedy!.value) * 100) / 100;
  const firstFeasible = ga ? ga.history.findIndex((h) => h > 0) : -1;
  const plan: GamePlan = {
    starters,
    minutes: [...minutes].map(([player_id, m]) => ({ player_id, minutes: m })).sort((a, b) => b.minutes - a.minutes),
    objective: value,
    feasible: true,
    seconds: ga ? Math.round(ga.seconds * 1000) / 1000 : 0,
    history: ga?.history ?? [],
  };
  const gaSummary: PlanResult["ga"] = ga
    ? { objective: Math.round(ga.objective * 100) / 100, feasible: ga.feasible, seconds: plan.seconds, first_feasible: firstFeasible < 0 ? null : firstFeasible, settings: GA_SETTINGS }
    : null;

  const starterIds = new Set(starters.map((s) => s.player_id));
  const rotationIds = [...minutes.keys()];
  const ranked = rotationIds.slice().sort((a, b) => (ctx.v.get(b) ?? 0) - (ctx.v.get(a) ?? 0));
  const ruleValue = (fill: (m: Map<string, number>) => void) => {
    const m = new Map(rotationIds.map((id) => [id, 0]));
    fill(m);
    // Rule plans obey the same caps: clip, then hand the freed blocks to players with room, best first.
    let freed = 0;
    for (const id of rotationIds) {
      const c = cap(pool.find((p) => p.id === id)!, starterIds.has(id));
      const v = m.get(id) ?? 0;
      if (v > c) {
        freed += v - c;
        m.set(id, c);
      }
    }
    for (const id of ranked) {
      const c = cap(pool.find((p) => p.id === id)!, starterIds.has(id));
      const add = Math.min(freed, c - (m.get(id) ?? 0));
      if (add > 0) {
        m.set(id, (m.get(id) ?? 0) + add);
        freed -= add;
      }
    }
    return Math.round(objective(ctx, starters, m) * 100) / 100;
  };
  const spread = (m: Map<string, number>, ids: string[], blocks: number) => {
    for (let k = 0; k < blocks; k++) {
      const id = ids[k % ids.length]!;
      m.set(id, (m.get(id) ?? 0) + LIMITS.step);
    }
  };
  const rule_plans = [
    {
      name: "Best 5 play most",
      objective: ruleValue((m) => {
        starters.forEach((s) => m.set(s.player_id, cap(pool.find((p) => p.id === s.player_id)!, true)));
        const left = (LIMITS.total - [...m.values()].reduce((a, b) => a + b, 0)) / LIMITS.step;
        spread(m, ranked.filter((id) => !starterIds.has(id)), left);
      }),
    },
    { name: "Equal minutes", objective: ruleValue((m) => spread(m, ranked, BLOCKS)) },
    {
      name: "Predicted minutes",
      objective: ruleValue((m) => {
        const pm = rotationIds.map((id) => pool.find((p) => p.id === id)?.minutes ?? 0);
        const sum = pm.reduce((a, b) => a + b, 0) || 1;
        rotationIds.forEach((id, i) => m.set(id, Math.floor(((pm[i] ?? 0) / sum) * BLOCKS) * LIMITS.step));
        const left = (LIMITS.total - [...m.values()].reduce((a, b) => a + b, 0)) / LIMITS.step;
        spread(m, ranked, left);
      }),
    },
  ];

  const contingencies = withContingencies
    ? rotationIds
        .map((id) => pool.find((p) => p.id === id)!)
        .filter((p) => p.status === "Questionable" || p.status === "Doubtful")
        .map((p) => {
          const alt = solve({ ...input, locks: { ...input.locks, [p.id]: "out" } }, false);
          return alt.plan ? { player_id: p.id, plan: alt.plan, value_change: Math.round((alt.plan.objective - value) * 100) / 100 } : null;
        })
        .filter((c): c is NonNullable<typeof c> => c !== null)
    : [];

  let seeds: PlanResult["seeds"] = null;
  if (input.seeds === 10) {
    const runs = Array.from({ length: 10 }, (_, k) => run(GA_SETTINGS.seed + k));
    const ok = runs.filter((r) => r.feasible).map((r) => r.objective);
    const mean = ok.reduce((a, b) => a + b, 0) / Math.max(1, ok.length);
    seeds = { mean: Math.round(mean * 100) / 100, spread: ok.length ? Math.round((Math.max(...ok) - Math.min(...ok)) * 100) / 100 : 0, feasible_share: ok.length / runs.length };
  }
  return { lock_error: null, notice, players, plan, limits: LIMITS, seeds, contingencies, rule_plans, ga: gaSummary, greedy_value: greedy ? Math.round(greedy.value * 100) / 100 : null, solver: useGa ? "ga" : "greedy" };
}

// Value of given minutes (real minutes in the review), with the same values per minute and diminishing returns.
// Real minutes can be any number, overtime included, so a part block counts in proportion.
export function valueOfMinutes(pool: PoolPlayer[], profile: Profile, rho: number, minutes: Map<string, number>) {
  const w = profileWeights(profile);
  let total = 0;
  for (const [id, m] of minutes) {
    const p = pool.find((x) => x.id === id);
    if (!p) continue;
    const v = vpm(p, w);
    const full = Math.floor(m / LIMITS.step);
    total += playerValue(v, 1, full * LIMITS.step, rho) + v * (m - full * LIMITS.step) * (1 - rho) ** full;
  }
  return Math.round(total * 100) / 100;
}
