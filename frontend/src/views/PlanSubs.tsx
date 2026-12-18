import { useMemo, useState } from "react";
import { MY_TEAM_ID, postPlan, postSubstitutions, type GamePlayers, type PlanResult, type PlanScoreRequest, type SubstitutionsResult } from "../api";
import { CompareBars, LineChart } from "../components/charts";
import { GameClock } from "../components/GameClock";
import { Timeline } from "../components/Timeline";
import { Await, Empty, Segmented, Src, TabPanel, Tabs, Term } from "../components/ui";
import { useResource, type Resource } from "../hooks/useResource";
import { pct, signed } from "../lib/format";

const RHO = 0.04;

// The Substitutions tab of the hub: the MDP substitution order of the plan shown, and why the plan is
// what it is (simple rules, the GA search, seeds, contingencies, and both formulations).
export function PlanSubs({ gameId, request, result, roster }: { gameId: string; request: PlanScoreRequest; result: PlanResult; roster: GamePlayers }) {
  const req = { locks: request.locks, profile: request.profile, rho: RHO, availability_threshold: 0.5, max_rotation: request.max_rotation, caps: request.caps };
  const subs = useResource(() => postSubstitutions(MY_TEAM_ID, gameId, req), [gameId, JSON.stringify(req)]);
  const names = useMemo(() => new Map(roster.players.map((x) => [x.player_id, x])), [roster]);
  return (
    <div className="hub-subs">
      <section className="board" aria-labelledby="order-h">
        <SubstitutionOrder subs={subs} plan={result} names={names} />
      </section>
      <WhyPanel gameId={gameId} request={req} result={result} names={names} />
    </div>
  );
}

type Why = "rules" | "search" | "seeds" | "sits" | "how";

function WhyPanel({ gameId, request, result, names }: { gameId: string; request: Omit<Parameters<typeof postPlan>[2], "seeds">; result: PlanResult; names: Map<string, { name: string }> }) {
  const [tab, setTab] = useState<Why>("rules");
  const [seeds, setSeeds] = useState(false);
  const tenSeeds = useResource(() => (seeds ? postPlan(MY_TEAM_ID, gameId, { ...request, seeds: 10 }) : Promise.resolve(null)), [seeds, gameId, JSON.stringify(request)]);
  const plan = result.plan;
  const ga = result.ga;
  return (
    <section className="board" aria-labelledby="why-h">
      <header>
        <h2 id="why-h">Why this plan</h2>
      </header>
      <Tabs
        id="why"
        label="Evidence for the plan"
        value={tab}
        onChange={setTab}
        tabs={[
          ["rules", "Rules"],
          ["search", "Search"],
          ["seeds", "Seeds"],
          ["sits", "If out"],
          ["how", "How it works"],
        ]}
      />
      <TabPanel id="why" value={tab}>
        {!plan ? (
          <p className="dim">No plan to explain.</p>
        ) : tab === "rules" ? (
          <>
            <p className="dim" style={{ fontSize: 13, marginBottom: 10 }}>
              Same players and starters, scored with the same <Term k="planValue">plan value</Term>.
            </p>
            <CompareBars rows={[{ name: "This plan", value: plan.objective, tag: result.solver === "ga" ? "GA" : "Greedy" }, ...result.rule_plans.map((r) => ({ name: r.name, value: r.objective }))]} format={(v) => v.toFixed(1)} />
          </>
        ) : tab === "search" ? (
          <div style={{ display: "grid", gap: 10 }}>
            <div className="stats">
              <div className="stat">
                <small>
                  <Term k="ga">Genetic algorithm</Term>
                </small>
                <strong className="num">{ga ? (ga.feasible ? ga.objective.toFixed(1) : "No plan") : "-"}</strong>
              </div>
              <div className="stat">
                <small>Greedy start</small>
                <strong className="num">{result.greedy_value?.toFixed(1) ?? "-"}</strong>
              </div>
              <div className="stat">
                <small>Plan used</small>
                <strong className="mint">
                  <Src k="plan">{result.solver === "ga" ? "GA" : "Greedy"}</Src>
                </strong>
              </div>
            </div>
            <p className="dim" style={{ fontSize: 13 }}>
              The GA runs with the settings of the decisions service ({ga ? `${ga.settings.population} plans, ${ga.settings.generations} generations, seed ${ga.settings.seed}` : "-"}) in{" "}
              {ga ? `${(ga.seconds * 1000).toFixed(0)} ms` : "-"}.{" "}
              {ga && result.greedy_value
                ? !ga.feasible
                  ? "It found no plan inside every limit, so the plan uses the greedy one."
                  : ga.objective > result.greedy_value + 1e-6
                    ? `It starts from the greedy plan and improves it by ${((ga.objective / result.greedy_value - 1) * 100).toFixed(2)}%.`
                    : "It starts from the greedy plan (a warm start) and finds nothing better in 300 generations: the greedy plan is a local optimum for its crossover and mutation. From a random start only, as in the backend, it ends 1 to 5% below."
                : ""}
            </p>
            {plan.history.length > 0 && ga?.first_feasible !== null && ga?.first_feasible !== undefined && (
              <>
                <LineChart series={[{ name: "best", values: plan.history.slice(ga.first_feasible), color: "var(--mint)" }]} label="Best plan value of the GA by generation" />
                <p className="faint" style={{ fontSize: 12 }}>
                  Best plan value of each generation, from generation {ga.first_feasible + 1}, the first with a plan inside every limit. Before it, the penalty of 1,000 per unit outside a limit dominates.
                </p>
              </>
            )}
          </div>
        ) : tab === "seeds" ? (
          <div style={{ display: "grid", gap: 10 }}>
            <p className="dim" style={{ fontSize: 13 }}>
              The GA draws random numbers. 10 <Term k="seeds">seeds</Term> (42 to 51) show how much its answer depends on luck.
            </p>
            {!seeds ? (
              <button className="btn small" onClick={() => setSeeds(true)}>
                Run 10 seeds
              </button>
            ) : (
              <Await r={tenSeeds} what="10 GA runs">
                {(r) =>
                  r?.seeds ? (
                    <p>
                      Mean <b className="num">{r.seeds.mean.toFixed(1)}</b>, spread <b className="num">{r.seeds.spread.toFixed(1)}</b>, {pct(r.seeds.feasible_share)} of the runs inside every limit. Greedy check{" "}
                      <b className="num">{r.greedy_value?.toFixed(1)}</b>.
                    </p>
                  ) : (
                    <p className="dim">No seed run for this plan.</p>
                  )
                }
              </Await>
            )}
          </div>
        ) : tab === "sits" ? (
          result.contingencies.length ? (
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              {result.contingencies.map((c) => (
                <li key={c.player_id}>
                  Without {names.get(c.player_id)?.name}: plan value{" "}
                  <Src k="plan" extra="The plan solved again with this player locked Out.">
                    {signed(c.value_change)}
                  </Src>
                </li>
              ))}
            </ul>
          ) : (
            <p className="dim">
              No one in the rotation is Questionable or Doubtful on the report, so there is no <Term k="contingency">contingency plan</Term> for this game.
            </p>
          )
        ) : (
          <Formulations />
        )}
      </TabPanel>
    </section>
  );
}

// The two decision problems, stated as in the PLNTDIA slides.
function Formulations() {
  return (
    <div className="formulation">
      <h3>Game plan: a genetic algorithm</h3>
      <dl>
        <dt>Chromosome</dt>
        <dd>1 gene per player: bench, play m minutes (8 to 36, steps of 4), or start in slot G, F or C with m minutes (20 or more).</dd>
        <dt>Fitness</dt>
        <dd>Plan value of the options, minus 1,000 times the distance outside the limits.</dd>
        <dt>Limits</dt>
        <dd>240 minutes; 5 to N players (your rotation size); exactly 2 G, 2 F, 1 C starters. Caps per player: 28 when tired, predicted minutes + 10.</dd>
        <dt>Prototype changes</dt>
        <dd>Against backend/config.yaml: values per minute over the league rate with 4% less per extra 4 minutes (the backend is linear), 5 to 12 players (8 to 10), a G-F player may start at G or F (exact match), the cap of predicted + 10 minutes, and the greedy warm start.</dd>
        <dt>Operators</dt>
        <dd>Tournament of 3, uniform crossover, random reset of a gene with chance 0.05, 2 elites, 100 plans, 300 generations, seed 42.</dd>
        <dt>Warm start</dt>
        <dd>A greedy allocation of 4-minute blocks over the 30 best starting fives, a heuristic, is one chromosome of the first generation; the other 99 are random.</dd>
      </dl>
      <h3>Substitution order: a finite-horizon MDP</h3>
      <dl>
        <dt>States</dt>
        <dd>Block of the quarter, blocks left for each player, run of blocks in a row for each player, previous lineup, game context.</dd>
        <dt>Actions</dt>
        <dd>The five on court for the next 4 minutes, among those with blocks left. A player with as many blocks left as the quarter must play.</dd>
        <dt>Transitions</dt>
        <dd>Deterministic for the minutes; the context (balanced, need passing, need rebounds) stays with chance 0.6, else moves to another.</dd>
        <dt>Reward</dt>
        <dd>Value on court times (1 - 0.08 x run), plus a context bonus, minus 0.15 per player who enters.</dd>
        <dt>Solution</dt>
        <dd>Exact backward induction (memoised value iteration) for each quarter; the streaks reset at each break. The policy is played once per context.</dd>
      </dl>
    </div>
  );
}

const CONTEXT_LABEL: Record<string, string> = { balanced: "Balanced", playmaking: "Need passing", rebounding: "Need rebounds" };

function SubstitutionOrder({ subs, plan, names }: { subs: Resource<SubstitutionsResult>; plan: PlanResult; names: Map<string, { name: string; position: string | null }> }) {
  const [context, setContext] = useState("balanced");
  const [minute, setMinute] = useState(0);
  const minutes = useMemo(() => new Map(plan.plan?.minutes.map((m) => [m.player_id, m.minutes]) ?? []), [plan]);
  const starters = useMemo(() => new Set(plan.plan?.starters.map((s) => s.player_id) ?? []), [plan]);
  return (
    <>
      <header>
        <h2 id="order-h">
          <Src k="mdp">Substitution order</Src>, 48 minutes
        </h2>
        <span className="note">
          <Term k="mdp">MDP</Term> lineup for each 4-minute block. › marks where a player enters.
        </span>
        <div className="right">
          <span className="dim" style={{ fontSize: 13 }}>
            <Term k="context">Context</Term>
          </span>
          <Segmented small label="Game context" value={context} onChange={setContext} options={Object.entries(CONTEXT_LABEL).map(([value, label]) => ({ value, label }))} />
        </div>
      </header>
      <Await r={subs} what="the substitution order" slowNote="The MDP solves every quarter exactly.">
        {(s) => {
          if (s.error || s.lock_error) return <Empty title="No MDP plan">{s.error ?? s.lock_error}</Empty>;
          const path = s.paths.find((p) => p.context === context) ?? s.paths[0];
          if (!path) return <Empty title="No MDP plan">The MDP returned no lineups.</Empty>;
          return (
            <>
              {s.fallback && (
                <div className="notice" style={{ marginBottom: 10 }}>
                  {s.fallback}
                </div>
              )}
              <GameClock
                lineups={path.lineups}
                players={new Map([...names].map(([id, p]) => [id, { name: p.name, position: p.position ?? "" }]))}
                minute={minute}
                onMinute={setMinute}
              />
              <Timeline
                lineups={path.lineups}
                players={[...minutes.keys()].map((id) => ({ id, name: names.get(id)?.name ?? id }))}
                starters={starters}
                minutes={minutes}
                selected={Math.min(path.lineups.length - 1, Math.floor(minute / (48 / path.lineups.length)))}
                onSelect={(b) => setMinute(b * (48 / path.lineups.length))}
              />
              <p className="faint" style={{ fontSize: 13, marginTop: 8 }}>
                MDP solve: {s.states.toLocaleString("en")} states, {Math.round(s.seconds * 1000)} ms in this browser. Expected value{" "}
                <Src k="mdp" extra="Sum over the 4 quarters, each from a balanced start.">
                  {s.expected_value.toFixed(1)}
                </Src>
                . Contexts are coach scenarios, not forecasts: each keeps the same minutes and changes the order.
              </p>
            </>
          );
        }}
      </Await>
    </>
  );
}
