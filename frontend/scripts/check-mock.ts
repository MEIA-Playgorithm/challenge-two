// Checks that the invented numbers stay internally consistent. Run: npm run check:mock
import { strict as assert } from "node:assert";
import { DEMO_GAME_ID, GAMES, gameById } from "../src/api/mock/facts";
import { ahp, planChecks, poolFrom, solve } from "../src/api/mock/plan";
import { substitutionOrder } from "../src/api/mock/mdp";
import { expectedWins, gamePlayers, normalCdf, winChance } from "../src/api/mock/predict";
import { gameRead, scorePlan } from "../src/api/mock/gameplan";
import { atLeast, horizon } from "../src/api/mock/horizon";
import { activateVersion, activeModels, activeVersion, modelVersions, trainVersion } from "../src/api/mock/versions";

let solves = 0;
for (const game of [gameById(DEMO_GAME_ID)!, GAMES[20]!, GAMES[60]!]) {
  const players = gamePlayers(game, "us").players;
  const pool = poolFrom(players);
  for (const p of players) assert.equal(p.availability, p.status === "Out" || p.status === "Doubtful" ? 0 : 1, `${p.name}: the chance to play follows the rule`);
  const base = Object.fromEntries(players.filter((p) => p.status === "Out").map((p) => [p.player_id, "out" as const]));
  for (const profile of ["balanced", "scoring", "rebounding", "playmaking"] as const) {
    const input = { pool, locks: base, profile, rho: 0.04, threshold: 0.5, max_rotation: 12 };
    const free = solve(input);
    assert.ok(free.plan, `${game.date} ${profile}: no plan`);
    for (const r of free.rule_plans) assert.ok(free.plan.objective >= r.objective - 1e-6, `rule plan ${r.name} beats the plan`);
    const subs = substitutionOrder(pool, free.plan, profile, null);
    assert.ok(!subs.error, `MDP error: ${subs.error}`);
    for (const path of subs.paths) {
      assert.ok(path.lineups.length === 12 && path.lineups.every((l) => l.length === 5 && new Set(l).size === 5), "12 blocks of 5 different players");
      for (const m of free.plan.minutes) assert.equal(path.lineups.filter((l) => l.includes(m.player_id)).length * 4, m.minutes, "grid matches minutes");
    }
    for (const p of pool.filter((x) => x.hasPrediction && !base[x.id])) {
      for (const lock of ["starter", "out"] as const) {
        const r = solve({ ...input, locks: { ...base, [p.id]: lock }, solver: "greedy" });
        solves++;
        if (!r.plan) continue;
        assert.equal(r.plan.minutes.reduce((a, m) => a + m.minutes, 0), 240, "240 minutes");
        assert.ok(r.plan.minutes.length >= 5 && r.plan.minutes.length <= 12, "5 to 12 players");
        assert.equal(r.plan.starters.map((s) => s.slot).sort().join(""), "CFFGG", "2 G, 2 F, 1 C");
        // The planner is a heuristic, so allow it 0.5%.
        assert.ok(r.plan.objective <= free.plan.objective * 1.005, `a ${lock} lock on ${p.name} raised the value`);
        if (lock === "starter") assert.ok(r.plan.starters.some((s) => s.player_id === p.id), "Starter lock is honoured");
        if (lock === "out") assert.ok(!r.plan.minutes.some((m) => m.player_id === p.id), "Out lock is honoured");
      }
    }
  }
  const read = gameRead(game);
  assert.ok(read.priorities.consistent, "game read weights pass the AHP consistency check");
  const model = read.options[0]!.score;
  for (const o of read.options) assert.ok(model.production_change >= o.score.production_change - 0.01, `the ${o.name} plan fits the matchup better than the model plan`);
  for (const o of read.options) assert.ok(o.score.win_probability === null || (o.score.win_probability > 0 && o.score.win_probability < 1), "win chance in (0, 1)");
  for (const o of read.options) assert.ok(Math.sign(o.score.margin_change) === Math.sign(o.score.production_change), "the margin moves with the production");
  const checks = planChecks({ pool, locks: base, profile: "balanced", rho: 0.04, threshold: 0.5 });
  assert.ok(checks.runs.feasible_share > 0 && checks.runs.spread >= 0, "the 10 runs find plans");
  for (const c of checks.contingencies) assert.equal(players.find((p) => p.player_id === c.player_id)?.status, "Questionable", "contingencies are for Questionable players");
  const tight = scorePlan(game, { ...model.request, max_rotation: 8 });
  if (tight.result.plan) assert.ok(tight.result.plan.minutes.length <= 8, "the rotation size choice is honoured");
  const w = winChance(game);
  const margin = w.intercept + w.drivers.reduce((a, d) => a + d.points, 0);
  assert.ok(Math.abs(margin - w.margin) < 1e-9, "the intercept and the drivers add up to the margin");
  assert.ok(Math.abs(normalCdf(w.margin / w.sigma) - w.win_probability) < 0.001, "the margin and sigma give the win chance");
}
const custom = ahp({ pairs: [{ a: "points", b: "rebounds", value: 3 }, { a: "points", b: "assists", value: 2 }, { a: "assists", b: "rebounds", value: 2 }] });
assert.ok(Math.abs(custom.weights.points + custom.weights.rebounds + custom.weights.assists - 1) < 1e-9, "weights sum to 1");
assert.ok(!("actual_final_wins" in expectedWins(51, 50)), "the real final total never reaches the screen");
const EFFORT_MINUTES = { light: 28, normal: 32, push: 36 };
for (const i of [20, 51, 75]) {
  const h = horizon(GAMES[i]!.game_id, { games: 3, target: 2, locks: {}, profile: "balanced", max_rotation: 12 });
  assert.deepEqual(h.strategies.map((s) => s.name), ["mdp", "closest_game", "game_by_game"]);
  const managed = new Set(h.players.filter((p) => p.load_managed).map((p) => p.player_id));
  for (const s of h.strategies) {
    const caps = s.games.map((g) => EFFORT_MINUTES[g.effort]);
    assert.ok(caps.reduce((a, b) => a + b, 0) <= h.budget, `${s.name}: horizon budget`);
    s.games.forEach((g, k) => {
      if (g.minutes.length) assert.equal(g.minutes.reduce((a, m) => a + m.minutes, 0), 240, `${s.name} game ${k + 1}: 240 minutes`);
      for (const m of g.minutes) assert.ok(m.minutes <= caps[k]!, "effort cap");
      if (h.games[k]!.back_to_back) {
        assert.ok(caps[k - 1]! + caps[k]! <= h.back_to_back_budget, "back-to-back budget");
        assert.ok(!g.minutes.some((m) => managed.has(m.player_id)), "load managed players rest");
      }
    });
    assert.ok(Math.abs(s.expected_wins - s.games.reduce((a, g) => a + g.win_probability, 0)) < 0.002, "expected wins add up");
  }
  const best = h.strategies[0]!;
  assert.equal(best.policy.length, 6, "a policy for each game and number of wins");
  assert.ok(h.games.every((g) => g.swing >= 0 && g.swing <= 1), "swing is a probability gap");
  assert.ok(h.strategies.every((s) => best.target_probability >= s.target_probability), "best strategy has the best goal chance");
}
const last = horizon(GAMES[GAMES.length - 1]!.game_id, { games: 3, target: 1, locks: {}, profile: "balanced", max_rotation: 12 });
assert.equal(last.games.length, 1, "the last game plans 1 game");
assert.ok(Math.abs(atLeast([0.5, 0.5], 1) - 0.75) < 1e-9 && Math.abs(atLeast([0.5, 0.5, 0.5], 3) - 0.125) < 1e-9, "goal chance convolution");
const trained = trainVersion("game_result");
assert.ok(!trained.active && activeVersion("game_result").version === 1, "a new version is not active");
activateVersion("game_result", trained.version);
assert.equal(activeModels().filter((m) => m.name === "game_result").length, 1, "one active version per model");
assert.equal(winChance(GAMES[20]!).model_version, trained.version, "the win chance names the active version");
assert.equal(modelVersions("game_result")[0]!.version, trained.version, "newest first");
console.log(`mock checks pass (${solves} locked plans)`);
