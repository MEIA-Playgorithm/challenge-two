import { useState } from "react";
import { postPlanChecks, type PlanPlayer, type PlanRequest, type PlanResult, type SubstitutionsResult } from "../api";
import { CompareBars, LineChart } from "../components/charts";
import { Await, Src, TabPanel, Tabs, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { lastName, nameList, pct } from "../lib/format";
import { useReplay } from "../state/replay";

type Why = "rules" | "sure" | "how";

const RULE_NAME: Record<string, string> = {
  "Best 5 play most": "Starters play the most they can",
  "Equal minutes": "Equal minutes for everybody",
  "Predicted minutes": "Expected minutes for everybody",
};
const SAME_SCORE = 0.01; // 10 tries within 1% of the score are the same answer

const CLOSE_RULE = 0.02; // a rule within 2% of the score is close behind

const place = (n: number) => `${n}${n === 1 ? "st" : n === 2 ? "nd" : n === 3 ? "rd" : "th"}`;

// The proof behind a plan: against simple rules, if the answer is stable, and the methods. Page: Trust (Decisions).
export function PlanProof({ gameId, request, result, solve }: { gameId: string; request: PlanRequest; result: PlanResult; solve: SubstitutionsResult | null }) {
  const { team } = useReplay();
  const [tab, setTab] = useState<Why>("rules");
  const [wanted, setWanted] = useState(false); // the check plans the game 10 times, so it loads only when asked for
  const checks = useResource(() => (wanted ? postPlanChecks(team.id, gameId, request) : Promise.resolve(null)), [wanted, team.id, gameId, JSON.stringify(request)]);
  const plan = result.plan;
  const rule = [...result.rule_plans].sort((a, b) => b.objective - a.objective)[0];
  return (
    <>
      <Tabs
        id="why"
        label="The proof of the plan"
        value={tab}
        onChange={setTab}
        tabs={[
          ["rules", "Against simple rules"],
          ["sure", "How sure?"],
          ["how", "Technical detail"],
        ]}
      />
      <TabPanel id="why" value={tab}>
        {!plan ? (
          <p className="dim">There is no plan to explain. Change the rotation first.</p>
        ) : tab === "rules" ? (
          <div className="bench-why">
            <p>
              {rule && plan.objective > rule.objective ? (
                <>
                  <b>This plan scores higher than {result.rule_plans.length} simple ways to share the minutes.</b> The closest one is {(plan.objective - rule.objective).toFixed(0)} behind
                  {plan.objective - rule.objective < plan.objective * CLOSE_RULE ? ", so the gain over it is small" : ""}. All use the same players and starters.
                </>
              ) : (
                <>
                  <b>A simple rule does as well as this plan.</b> You can use either one.
                </>
              )}
            </p>
            <CompareBars rows={[{ name: "This plan", value: plan.objective }, ...result.rule_plans.map((r) => ({ name: RULE_NAME[r.name] ?? r.name, value: r.objective }))]} format={(v) => v.toFixed(0)} fromZero />
            <p className="dim">
              The <Term k="planValue">score</Term> adds what each player should give in his minutes and how much he helps the team to win. It takes points away when a player is far from his expected minutes or out of position. It compares ways to share the
              minutes. It is not a promise to win.
            </p>
          </div>
        ) : tab === "sure" ? (
          <div className="bench-why">
            <p>
              The app tries thousands of plans and keeps the best one. To see if it was only lucky, it can start again <Term k="seeds">10 times</Term> and compare the answers.
            </p>
            {!wanted ? (
              <p>
                <button className="btn small primary" onClick={() => setWanted(true)}>
                  Plan this game 10 times
                </button>
              </p>
            ) : (
              <Await r={checks} what="the 10 plans" slowNote="The app plans the game 10 times.">
                {(c) =>
                  c && (
                    <div role="status" className="bench-why">
                      <p className="bench-big">{c.runs.spread <= c.runs.mean * SAME_SCORE ? "Every try gave a plan about as good" : "The tries gave different plans"}</p>
                      <p>
                        The best and the worst of the 10 are <b className="num">{c.runs.spread.toFixed(1)}</b> apart, on a score of about <b className="num">{c.runs.mean.toFixed(0)}</b>.{" "}
                        {c.runs.feasible_share === 1 ? "All 10 follow every limit on minutes and positions." : `${pct(c.runs.feasible_share)} of them follow every limit on minutes and positions.`}
                      </p>
                    </div>
                  )
                }
              </Await>
            )}
            <p className="dim">This checks the plan, not the game: an injury, fouls or a cold night can still change it.</p>
          </div>
        ) : (
          <div className="bench-why">
            <p className="dim">You do not need this to use the plan. It shows the methods behind it.</p>
            <SearchDetail result={result} />
            <PlanMethod />
            <OrderMethod solve={solve} />
          </div>
        )}
      </TabPanel>
    </>
  );
}

// One line for each player of the plan: his minutes, the expected ones, and the reason in words.
export function EachPlayer({ result, request }: { result: PlanResult; request: PlanRequest }) {
  const plan = result.plan!;
  const planned = new Map(plan.minutes.map((m) => [m.player_id, m.minutes]));
  const starts = new Set(plan.starters.map((s) => s.player_id));
  const ranked = result.players.filter((p) => p.availability > 0 || planned.has(p.player_id)).sort((a, b) => b.value_per_minute - a.value_per_minute);
  const rows = ranked.filter((p) => planned.has(p.player_id)).sort((a, b) => planned.get(b.player_id)! - planned.get(a.player_id)!);
  const left = ranked.filter((p) => !planned.has(p.player_id));
  const out = result.players.filter((p) => p.availability === 0 && !planned.has(p.player_id));
  const teamTired = rows.filter((p) => p.tired).length >= 5; // then 1 line says it for all
  const reason = (p: PlanPlayer) => {
    const parts: string[] = [];
    if (request.locks[p.player_id] === "starter") parts.push("you chose him to start");
    if (p.tired && !teamTired) parts.push("played yesterday, so fewer minutes at most");
    const text = parts.join(", ");
    return text && `${text.charAt(0).toUpperCase()}${text.slice(1)}.`;
  };
  return (
    <>
      <p className="tired-line">
        More value per minute brings more minutes, but the plan stays near the minutes that each player usually gets.
        {teamTired && " The team played yesterday, so nobody who played gets long minutes."}
      </p>
      <table className="table fold bench-players">
        <thead>
          <tr>
            <th>Player</th>
            <th className="r">Minutes</th>
            <th className="r">Expected</th>
            <th className="r">Value per minute</th>
            {rows.some(reason) && <th>Also</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((p) => (
            <tr key={p.player_id}>
              <td>
                <span className="name">{lastName(p.name)}</span> {starts.has(p.player_id) && <span className="dim">starter</span>}
              </td>
              <td className="r num" data-label="Minutes">
                <b>{planned.get(p.player_id)}</b>
              </td>
              <td className="r num" data-label="Expected">
                <Src k="minutes" cell>
                  {Math.round(p.predicted_minutes)}
                </Src>
              </td>
              <td className="r num" data-label="Value per minute">
                {place(ranked.indexOf(p) + 1)} of {ranked.length}
              </td>
              {rows.some(reason) && <td>{reason(p)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="faint bench-note">
        {left.length > 0 && `Can play, but not in this plan: ${nameList(left.map((p) => lastName(p.name)))}. `}
        {out.length > 0 && `Out: ${nameList(out.map((p) => lastName(p.name)))}. `}
        Value per minute counts points, rebounds and assists, not defence.
      </p>
    </>
  );
}

function SearchDetail({ result }: { result: PlanResult }) {
  const plan = result.plan!;
  const firstValid = plan.history.findIndex((score) => score !== null);
  return (
    <details className="bench-detail">
      <summary>How the search found this plan</summary>
      <div className="bench-why">
        <p className="dim">
          The <Term k="ga">genetic algorithm</Term> breeds 200 plans per generation, in 3 separate runs of 34 generations. A local search then improves the best plan of each run, 2 players at a time. The plan score went from {plan.history[firstValid]?.toFixed(1) ?? "n/a"} to <Src k="plan">{plan.objective.toFixed(1)}</Src>.
        </p>
        {firstValid >= 0 && (
          <LineChart series={[{ name: "best", values: plan.history.filter((score) => score !== null), color: "var(--mint)" }]} label="Best plan score of the genetic algorithm by generation" />
        )}
      </div>
    </details>
  );
}

// The two methods behind the plan, folded: a coach does not need them.
function PlanMethod() {
  return (
    <details className="formulation bench-detail">
      <summary>How the app sets the minutes (a genetic algorithm)</summary>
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
    </details>
  );
}

function OrderMethod({ solve }: { solve: SubstitutionsResult | null }) {
  return (
    <details className="formulation bench-detail">
      <summary>How the app orders the substitutions (a Markov decision process)</summary>
      <dl>
        <dt>Timeline</dt>
        <dd>The minutes of the plan never change. A timeline spreads them over the 4 quarters, and 1 decision process solves each quarter.</dd>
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
              {solve.states.toLocaleString("en")} states.
            </dd>
          </>
        )}
      </dl>
    </details>
  );
}
