import { useMemo, useState } from "react";
import { MY_TEAM_ID, postPlanChecks, postSubstitutions, type GamePlayers, type PlanRequest, type PlanResult, type SubstitutionsResult } from "../api";
import { CompareBars, LineChart } from "../components/charts";
import { GameClock } from "../components/GameClock";
import { Timeline } from "../components/Timeline";
import { Await, Empty, Segmented, Src, TabPanel, Tabs, Term } from "../components/ui";
import { useResource, type Resource } from "../hooks/useResource";
import { pct, signed } from "../lib/format";


// The Substitutions tab of the hub: the MDP substitution order of the plan shown, and why the plan is
// what it is (simple rules, the GA search, 10 runs, contingencies, and both formulations).
export function PlanSubs({ gameId, request, result, roster }: { gameId: string; request: PlanRequest; result: PlanResult; roster: GamePlayers }) {
  const subs = useResource(() => postSubstitutions(MY_TEAM_ID, gameId, request), [gameId, JSON.stringify(request)]);
  const names = useMemo(() => new Map(roster.players.map((x) => [x.player_id, x])), [roster]);
  return (
    <div className="hub-subs">
      <section className="board" aria-labelledby="order-h">
        <SubstitutionOrder subs={subs} plan={result} names={names} />
      </section>
      <WhyPanel gameId={gameId} request={request} result={result} names={names} />
    </div>
  );
}

type Why = "rules" | "search" | "seeds" | "sits" | "how";

function WhyPanel({ gameId, request, result, names }: { gameId: string; request: PlanRequest; result: PlanResult; names: Map<string, { name: string }> }) {
  const [tab, setTab] = useState<Why>("rules");
  const [wanted, setWanted] = useState(false); // the checks take 10 runs, so they load only when asked for
  const checks = useResource(() => (wanted ? postPlanChecks(MY_TEAM_ID, gameId, request) : Promise.resolve(null)), [wanted, gameId, JSON.stringify(request)]);
  const plan = result.plan;
  const firstValid = plan?.history.findIndex((score) => score !== null) ?? -1;
  return (
    <section className="board" aria-labelledby="why-h">
      <header>
        <h2 id="why-h">Why this plan</h2>
      </header>
      <Tabs
        id="why"
        label="Evidence for the plan"
        value={tab}
        onChange={(t) => {
          setTab(t);
          if (t === "sits") setWanted(true);
        }}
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
              Same players and starters, scored with the same <Term k="planValue">plan score</Term>.
            </p>
            <CompareBars rows={[{ name: "This plan", value: plan.objective, tag: "GA" }, ...result.rule_plans.map((r) => ({ name: r.name, value: r.objective }))]} format={(v) => v.toFixed(1)} />
          </>
        ) : tab === "search" ? (
          <div style={{ display: "grid", gap: 10 }}>
            <div className="stats">
              <div className="stat">
                <small>
                  <Term k="planValue">Plan score</Term>
                </small>
                <strong className="num mint">
                  <Src k="plan">{plan.objective.toFixed(1)}</Src>
                </strong>
              </div>
              <div className="stat">
                <small>First valid plan</small>
                <strong className="num">{plan.history[firstValid]?.toFixed(1) ?? "-"}</strong>
              </div>
              <div className="stat">
                <small>Time</small>
                <strong className="num">{(plan.seconds * 1000).toFixed(0)} ms</strong>
              </div>
            </div>
            <p className="dim" style={{ fontSize: 13 }}>
              The <Term k="ga">genetic algorithm</Term> of the decisions service breeds 200 plans per generation for 300 generations, with seed 42.
            </p>
            {firstValid >= 0 && (
              <>
                <LineChart series={[{ name: "best", values: plan.history.filter((score) => score !== null), color: "var(--mint)" }]} label="Best plan score of the genetic algorithm by generation" />
                <p className="faint" style={{ fontSize: 12 }}>
                  Best plan score found so far in each generation, from generation {firstValid + 1}. Before that generation, no plan was inside every limit.
                </p>
              </>
            )}
          </div>
        ) : tab === "seeds" ? (
          <div style={{ display: "grid", gap: 10 }}>
            <p className="dim" style={{ fontSize: 13 }}>
              The GA draws random numbers. In each of <Term k="seeds">10 runs</Term>, the players come in a different order, so the search takes a different path.
            </p>
            {!wanted ? (
              <button className="btn small" onClick={() => setWanted(true)}>
                Run 10 times
              </button>
            ) : (
              <Await r={checks} what="10 GA runs">
                {(c) =>
                  c && (
                    <p>
                      Mean <b className="num">{c.runs.mean.toFixed(1)}</b>, spread <b className="num">{c.runs.spread.toFixed(1)}</b>, {pct(c.runs.feasible_share)} of the runs inside every limit.
                    </p>
                  )
                }
              </Await>
            )}
          </div>
        ) : tab === "sits" ? (
          <Await r={checks} what="the contingency plans">
            {(c) =>
              c &&
              (c.contingencies.length ? (
                <ul style={{ margin: 0, paddingLeft: 18 }}>
                  {c.contingencies.map((x) => (
                    <li key={x.player_id}>
                      Without {names.get(x.player_id)?.name}: plan score{" "}
                      <Src k="plan" extra="The change when the game is planned again without this player.">
                        {signed(x.value_change)}
                      </Src>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="dim">
                  No player in the plan is Questionable, so there is no <Term k="contingency">contingency plan</Term> for this game.
                </p>
              ))
            }
          </Await>
        ) : (
          <Formulations />
        )}
      </TabPanel>
    </section>
  );
}

// The two decision problems that the decisions service solves.
function Formulations() {
  return (
    <div className="formulation">
      <h3>Game plan: a genetic algorithm</h3>
      <dl>
        <dt>Chromosome</dt>
        <dd>1 gene per player: bench, play m minutes (8 to 36, steps of 4), or start in slot G, F or C with m minutes (20 or more).</dd>
        <dt>Plan score</dt>
        <dd>Value per minute times minutes times position fit (1 in his position, 0.8 in another starting slot), minus a cost for straying from the predicted minutes. A player who can play and stays on the bench has a cost too, for the minutes he loses. A player who is out has none.</dd>
        <dt>Fitness</dt>
        <dd>Plan score, minus a penalty for each broken limit, in proportion to how far outside it the plan is.</dd>
        <dt>Limits</dt>
        <dd>240 minutes; no more players than your rotation size; exactly 2 G, 2 F, 1 C starters; at most 36 minutes per player, or 32 when he played the day before; the caps from the next games, if you use them.</dd>
        <dt>Operators</dt>
        <dd>Tournament of 3, uniform crossover, random reset of a gene with chance 0.1, 2 elites, 200 plans per generation, 300 generations, seed 42. The first generation is random.</dd>
      </dl>
      <h3>Substitution order: a finite-horizon MDP</h3>
      <dl>
        <dt>Timeline</dt>
        <dd>The minutes of the plan never change. A timeline spreads them over the 4 quarters, and 1 MDP solves each quarter.</dd>
        <dt>States</dt>
        <dd>Block, blocks left for each player in the quarter, lineup before, game context (balanced, need passing, need rebounds).</dd>
        <dt>Actions</dt>
        <dd>A lineup of 5 that still lets every player spend his blocks. The first lineup of the game is the starting five.</dd>
        <dt>Transitions</dt>
        <dd>The context stays with chance 0.6, else changes to one of the other 2.</dd>
        <dt>Reward</dt>
        <dd>Value of the 5 players in the context, minus a cost for each player who comes on. No cost after a break between quarters.</dd>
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
                MDP solve: {s.states.toLocaleString("en")} states, {Math.round(s.seconds * 1000)} ms. Expected value{" "}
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
