import { useState } from "react";
import { postPlanChecks, type PlanRequest, type PlanResult, type SubstitutionsResult } from "../api";
import { CompareBars, LineChart } from "../components/charts";
import { Await, Src, TabPanel, Tabs, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { pct, signed } from "../lib/format";
import { useReplay } from "../state/replay";

// Why the plan is what it is: simple rules, the GA search, 10 runs, contingencies, and both formulations.
type Why = "rules" | "search" | "seeds" | "sits" | "ga" | "mdp";

export function PlanWhy({ gameId, request, result, names, solve }: { gameId: string; request: PlanRequest; result: PlanResult; names: Map<string, { name: string }>; solve: SubstitutionsResult | null }) {
  const { team } = useReplay();
  const [tab, setTab] = useState<Why>("rules");
  const [wanted, setWanted] = useState(false); // the checks take 10 runs, so they load only when asked for
  const checks = useResource(() => (wanted ? postPlanChecks(team.id, gameId, request) : Promise.resolve(null)), [wanted, team.id, gameId, JSON.stringify(request)]);
  const plan = result.plan;
  const firstValid = plan?.history.findIndex((score) => score !== null) ?? -1;
  return (
    <>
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
          ["ga", "Plan method"],
          ["mdp", "Order method"],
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
              The <Term k="ga">genetic algorithm</Term> of the decisions service breeds 200 plans per generation, in 3 separate runs of 34 generations, with seed 42. A local search then improves the best plan of each run, 2 players at a time.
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
        ) : tab === "ga" ? (
          <PlanMethod />
        ) : (
          <OrderMethod solve={solve} />
        )}
      </TabPanel>
    </>
  );
}

// The two decision problems that the decisions service solves.
function PlanMethod() {
  return (
    <div className="formulation">
      <h3>Game plan: a genetic algorithm</h3>
      <dl>
        <dt>Chromosome</dt>
        <dd>1 gene per player: bench, play m minutes (8 to 36, steps of 4), or start in slot G, F or C with m minutes (20 or more).</dd>
        <dt>Plan score</dt>
        <dd>Value per minute times minutes times position fit (1 in his position, 0.8 in another starting slot), minus a cost for straying from the predicted minutes, plus 5% of the predicted production of each starter, plus his starting-five coefficient (the points of margin that he adds to a starting five, or 0 when it is unknown). A player who can play and stays on the bench has a cost too, for the minutes he loses. A player who is out has none.</dd>
        <dt>Fitness</dt>
        <dd>Plan score, minus a penalty for each broken limit, in proportion to how far outside it the plan is.</dd>
        <dt>Limits</dt>
        <dd>240 minutes; no more players than your rotation size; exactly 2 G, 2 F, 1 C starters; at most 36 minutes per player, or 32 when he played the day before; the caps from the next games, if you use them.</dd>
        <dt>Operators</dt>
        <dd>Tournament of 3, uniform crossover, random reset of a gene with chance 0.05, 2 elites, 200 plans per generation, 3 runs of 34 generations, seed 42. The first generation of each run is random. The last step is a local search on the best plan of each run: the best change of 1 or 2 players, again and again until none helps.</dd>
      </dl>
    </div>
  );
}

function OrderMethod({ solve }: { solve: SubstitutionsResult | null }) {
  return (
    <div className="formulation">
      <h3>Substitution order: a finite-horizon MDP</h3>
      <dl>
        <dt>Timeline</dt>
        <dd>The minutes of the plan never change. A timeline spreads them over the 4 quarters, and 1 MDP solves each quarter.</dd>
        <dt>States</dt>
        <dd>Block, blocks left for each player in the quarter, blocks in a row of each player, game context (balanced, need passing, need rebounds).</dd>
        <dt>Actions</dt>
        <dd>A lineup of 5 that still lets every player spend his blocks. The first lineup of the game is the starting five.</dd>
        <dt>Transitions</dt>
        <dd>The context stays with chance 0.6, else changes to one of the other 2.</dd>
        <dt>Reward</dt>
        <dd>Value of the 5 players in the context, minus a cost for each player who comes on. A player loses 8% of his value for each block in a row that he played before. After a break between quarters, nobody is tired and a change costs nothing.</dd>
        {solve && (
          <>
            <dt>Solve</dt>
            <dd>
              {solve.states.toLocaleString("en")} states, {Math.round(solve.seconds * 1000)} ms.
            </dd>
          </>
        )}
      </dl>
    </div>
  );
}
