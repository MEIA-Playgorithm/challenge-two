// The substitution order as the exact finite-horizon MDP of the backend
// (backend/src/ai/decision/substitution_mdp.py and substitution_mdp_service.py), ported line for line,
// with one change: it is solved quarter by quarter. The backend solves the whole game at once and stops
// past 50,000 states, which a rotation of 10 or more players passes. Here the streaks reset at each
// quarter break and the lineup that ends a quarter is the previous lineup of the next one.
// A timeline gives each player his blocks of each quarter; the MDP then picks the five of every
// 4-minute block. State: (block, blocks left in the quarter per player, streak per player, previous
// lineup, context). Reward: value on court with fatigue, minus a cost per player who enters.
// The context (balanced, playmaking, rebounding) is a Markov chain that stays the same with chance 0.6.
import type { GamePlan, SubstitutionsResult } from "../index";
import { type PoolPlayer, profileWeights, vpm } from "./plan";
import type { Profile } from "../index";

export const CONTEXTS = ["balanced", "playmaking", "rebounding"] as const;
// backend/config.yaml: rotation, substitutions and substitution_mdp
export const MDP_SETTINGS = { block_minutes: 4, max_run: 3, persistence: 0.6, fatigue: 0.08, substitution_cost: 0.15, max_states: 50_000, context_bonus: 0.4 };
const QUARTERS = 4;
const LINEUP = 5;
const GAME_MINUTES = 48;

type Lineup = number[];

class StateLimitError extends Error {}

// The lineup of each block from a simple rule, or null. It only fixes the blocks of each quarter.
export function buildTimeline(minutes: number[], starters: boolean[], blocks: number, maxRun: number): Lineup[] | null {
  return greedyTimeline(minutes, starters, blocks, maxRun) ?? greedyTimeline(minutes, starters, blocks, null);
}

function greedyTimeline(minutes: number[], starters: boolean[], blocks: number, maxRun: number | null): Lineup[] | null {
  const n = minutes.length;
  const left = minutes.map((m) => Math.floor(m / MDP_SETTINGS.block_minutes));
  const run = Array<number>(n).fill(0);
  const lastPlayed = Array<number>(n).fill(-1);
  const timeline: Lineup[] = [];
  for (let block = 0; block < blocks; block++) {
    const blocksLeft = blocks - block;
    const tired = (i: number) => (maxRun !== null && run[i]! >= maxRun && left[i]! < blocksLeft ? 1 : 0);
    const order = [...Array(n).keys()].sort((a, b) => tired(a) - tired(b) || left[b]! - left[a]! || lastPlayed[a]! - lastPlayed[b]! || a - b);
    const chosen = block === 0 ? order.filter((i) => starters[i]) : order.slice(0, LINEUP);
    if (chosen.length !== LINEUP || chosen.some((i) => left[i]! <= 0)) return null;
    for (let i = 0; i < n; i++) {
      const plays = chosen.includes(i);
      run[i] = plays ? run[i]! + 1 : 0;
      if (plays) {
        left[i]!--;
        lastPlayed[i] = block;
      }
    }
    timeline.push([...chosen].sort((a, b) => a - b));
  }
  return left.every((x) => x === 0) ? timeline : null;
}

function combinations(items: number[], k: number): number[][] {
  const out: number[][] = [];
  const go = (start: number, acc: number[]) => {
    if (acc.length === k) return void out.push(acc);
    for (let i = start; i < items.length; i++) go(i + 1, [...acc, items[i]!]);
  };
  go(0, []);
  return out;
}

type State = { t: number; left: number[]; streak: number[]; prev: Lineup; ctx: number };
const key = (s: State) => `${s.t}|${s.left.join(",")}|${s.streak.join(",")}|${s.prev.join(",")}|${s.ctx}`;

class SubstitutionMdp {
  readonly starters: Lineup;
  readonly n: number;
  readonly quarterBlocks: number;
  readonly horizon: number;
  readonly values = new Map<string, number>();
  readonly decisions = new Map<string, Lineup>();
  readonly completions = new Map<string, boolean>();

  constructor(
    readonly budgets: number[][],
    starters: boolean[] | null, // the starting five opens the first quarter only
    readonly base: number[],
    readonly bonus: number[][],
    readonly transition: number[][],
    readonly opening: Lineup, // the lineup that ended the quarter before
  ) {
    this.starters = starters ? starters.flatMap((s, i) => (s ? [i] : [])) : [];
    this.n = base.length;
    this.quarterBlocks = budgets[0]!.reduce((a, b) => a + b, 0) / LINEUP;
    this.horizon = this.quarterBlocks * budgets.length;
  }

  initial(ctx = 0): State {
    return { t: 0, left: [...this.budgets[0]!], streak: Array(this.n).fill(0), prev: this.opening, ctx };
  }

  candidates(s: State): Lineup[] {
    if (s.t === 0 && this.starters.length) return [this.starters];
    const blocksLeft = this.quarterBlocks - (s.t % this.quarterBlocks);
    const must = [...Array(this.n).keys()].filter((i) => s.left[i] === blocksLeft);
    if (must.length > LINEUP) return [];
    const free = [...Array(this.n).keys()].filter((i) => s.left[i]! > 0 && s.left[i]! < blocksLeft);
    return combinations(free, LINEUP - must.length).map((rest) => [...must, ...rest].sort((a, b) => a - b));
  }

  next(s: State, lineup: Lineup): Omit<State, "ctx"> {
    let left = s.left.map((x, i) => x - (lineup.includes(i) ? 1 : 0));
    const streak = s.streak.map((x, i) => (lineup.includes(i) ? Math.min(x + 1, MDP_SETTINGS.max_run) : 0));
    if ((s.t + 1) % this.quarterBlocks === 0 && s.t + 1 < this.horizon) left = [...this.budgets[(s.t + 1) / this.quarterBlocks]!];
    return { t: s.t + 1, left, streak, prev: lineup };
  }

  canFinish(t: number, left: number[], streak: number[]): boolean {
    if (t === this.horizon) return true;
    const k = `${t}|${left.join(",")}|${streak.join(",")}`;
    let v = this.completions.get(k);
    if (v === undefined) {
      this.checkLimit();
      const s: State = { t, left, streak, prev: [], ctx: 0 };
      v = this.candidates(s).some((l) => l.every((i) => streak[i]! < MDP_SETTINGS.max_run) && this.finishes(this.next(s, l)));
      this.completions.set(k, v);
    }
    return v;
  }

  private finishes(a: Omit<State, "ctx">) {
    return this.canFinish(a.t, a.left, a.streak);
  }

  moves(s: State) {
    const all = this.candidates(s).map((l) => ({ lineup: l, after: this.next(s, l) }));
    const strict = all.filter((m) => m.lineup.every((i) => s.streak[i]! < MDP_SETTINGS.max_run) && this.finishes(m.after));
    return strict.length ? strict : all;
  }

  reward(s: State, lineup: Lineup) {
    const value = lineup.reduce((a, i) => a + (this.base[i]! + this.bonus[s.ctx]![i]!) * Math.max(0, 1 - MDP_SETTINGS.fatigue * s.streak[i]!), 0);
    const entering = s.prev.length === 0 ? 0 : lineup.filter((i) => !s.prev.includes(i)).length;
    return (value * MDP_SETTINGS.block_minutes) / GAME_MINUTES - MDP_SETTINGS.substitution_cost * entering;
  }

  value(s: State): number {
    if (s.t === this.horizon) return 0;
    const k = key(s);
    const known = this.values.get(k);
    if (known !== undefined) return known;
    this.checkLimit();
    let best = -Infinity;
    let chosen: Lineup = [];
    for (const { lineup, after } of this.moves(s)) {
      const future = CONTEXTS.reduce((a, _, c) => a + this.transition[s.ctx]![c]! * this.value({ ...after, ctx: c }), 0);
      const r = this.reward(s, lineup) + future;
      if (r > best + 1e-12) {
        best = r;
        chosen = lineup;
      }
    }
    this.values.set(k, best);
    this.decisions.set(k, chosen);
    return best;
  }

  checkLimit() {
    if (this.values.size + this.completions.size > MDP_SETTINGS.max_states) throw new StateLimitError();
  }

  play(context: number): Lineup[] {
    let s = this.initial(context);
    const out: Lineup[] = [];
    for (let t = 0; t < this.horizon; t++) {
      s = { ...s, ctx: context };
      this.value(s);
      const lineup = this.decisions.get(key(s))!;
      out.push(lineup);
      s = { ...this.next(s, lineup), ctx: context };
    }
    return out;
  }
}

// The MDP for a plan. The player values use the coach's priorities, so the order follows them too.
export function substitutionOrder(pool: PoolPlayer[], plan: GamePlan | null, profile: Profile, lockError: string | null): SubstitutionsResult {
  const blocks = GAME_MINUTES / MDP_SETTINGS.block_minutes;
  const base = { lock_error: lockError, block_minutes: MDP_SETTINGS.block_minutes, blocks, contexts: [...CONTEXTS], max_states: MDP_SETTINGS.max_states };
  const empty = (error: string | null): SubstitutionsResult => ({ ...base, error, paths: [], expected_value: 0, states: 0, seconds: 0, fallback: null });
  if (!plan) return empty(lockError ? null : "No plan");
  const playing = plan.minutes.filter((m) => m.minutes > 0);
  const ids = playing.map((m) => m.player_id);
  const starting = new Set(plan.starters.map((s) => s.player_id));
  const t0 = performance.now();
  const timeline = buildTimeline(
    playing.map((m) => m.minutes),
    ids.map((id) => starting.has(id)),
    blocks,
    MDP_SETTINGS.max_run,
  );
  if (!timeline) return empty("The minutes plan has no timeline: the starters or the blocks do not fit.");
  const qb = blocks / QUARTERS;
  const budgets = Array.from({ length: QUARTERS }, (_, q) => ids.map((_, i) => timeline.slice(q * qb, (q + 1) * qb).filter((l) => l.includes(i)).length));
  const byId = new Map(pool.map((p) => [p.id, p]));
  const w = profileWeights(profile);
  // per-game value of each player on the coach's weights; the context adds a share of his passing or rebounding
  const per = (id: string, weights: typeof w) => (byId.get(id) ? vpm(byId.get(id)!, weights) * GAME_MINUTES : 0);
  const values = ids.map((id) => per(id, w));
  const bonus = [ids.map(() => 0), ids.map((id) => MDP_SETTINGS.context_bonus * per(id, { points: 0, rebounds: 0, assists: 1 })), ids.map((id) => MDP_SETTINGS.context_bonus * per(id, { points: 0, rebounds: 1, assists: 0 }))];
  const p = MDP_SETTINGS.persistence;
  const transition = CONTEXTS.map((_, a) => CONTEXTS.map((__, b) => (a === b ? p : (1 - p) / 2)));
  const solved = new Map<string, SubstitutionMdp>(); // the contexts share a quarter when it opens with the same lineup
  const quarter = (q: number, opening: Lineup) => {
    const k = `${q}|${opening.join(",")}`;
    if (!solved.has(k)) solved.set(k, new SubstitutionMdp([budgets[q]!], q === 0 ? ids.map((id) => starting.has(id)) : null, values, bonus, transition, opening));
    return solved.get(k)!;
  };
  const named = (ls: Lineup[]) => ls.map((l) => l.map((i) => ids[i]!));
  try {
    let states = 0;
    let expected = 0;
    const paths = CONTEXTS.map((context, c) => {
      const lineups: Lineup[] = [];
      for (let q = 0; q < QUARTERS; q++) {
        const mdp = quarter(q, lineups[lineups.length - 1] ?? []);
        if (c === 0) expected += mdp.value(mdp.initial(0));
        lineups.push(...mdp.play(c));
      }
      return { context, lineups: named(lineups) };
    });
    for (const mdp of solved.values()) states += mdp.values.size;
    return { ...base, error: null, paths, expected_value: Math.round(expected * 100) / 100, states, seconds: (performance.now() - t0) / 1000, fallback: null };
  } catch (e) {
    if (!(e instanceof StateLimitError)) throw e;
    const lineups = named(timeline);
    return {
      ...base,
      error: null,
      paths: CONTEXTS.map((context) => ({ context, lineups })),
      expected_value: 0,
      states: MDP_SETTINGS.max_states,
      seconds: (performance.now() - t0) / 1000,
      fallback: `A quarter needs more than ${MDP_SETTINGS.max_states.toLocaleString("en")} MDP states, so the solver stopped. The grid shows the timeline rule it starts from: same minutes, no context.`,
    };
  }
}
