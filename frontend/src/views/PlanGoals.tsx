import { useState } from "react";
import { postGoals, type Goal, type GoalsResult, type PlanScore } from "../api";
import { describePair } from "../components/PlanControls";
import { Await, Src, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { lastName, nameList, pct } from "../lib/format";
import { useReplay } from "../state/replay";
import { minuteChanges, pointsBetween } from "./planText";

const PAIRS: [Goal, Goal][] = [
  ["win", "rest"],
  ["win", "young"],
  ["rest", "young"],
];
const GOAL_LABEL: Record<Goal, string> = { win: "Win tonight", rest: "Rest key players", young: "Play the young" };

// The names of the backend say how each plan is built. A new name shows as it is.
const PLAN_NAME: Record<string, string> = {
  "Short rotation": "8 players",
  "Usual plan": "Usual plan, 10 players",
  "Deep rotation": "12 players",
  "Short rotation, at most 32": "8 players, 32 min at most",
  "At most 32 minutes": "10 players, 32 min at most",
  "At most 28 minutes": "10 players, 28 min at most",
  "Deep rotation, at most 28": "12 players, 28 min at most",
  "Young players first": "Young players first",
};
const planLabel = (name: string) => PLAN_NAME[name] ?? name;

const toValue = (v: number) => (v >= 0 ? v + 1 : 1 / (1 - v)); // slider (-8 to 8) to the answer of a pair (1/9 to 9)

const toSlider = (ratio: number) => (ratio >= 1 ? Math.min(9, Math.round(ratio)) - 1 : 1 - Math.min(9, Math.round(1 / ratio)));

// The closest answers that agree: each pair becomes the ratio of the 2 weights that the answers give.
const agreeing = (g: GoalsResult) => PAIRS.map(([a, b]) => toSlider(g.weights[a] / g.weights[b]));

// What each goal can gain in this game: the step from the worst to the best plan. The coach compares these steps.
function steps(g: GoalsResult): Record<Goal, string> {
  return {
    win: `${pointsBetween(g.best.win, g.worst.win).toFixed(1)} points of win chance`,
    rest: `${g.worst.key_minutes - g.best.key_minutes} min less for key players`,
    young: `${g.best.young_minutes - g.worst.young_minutes} min more for the young`,
  };
}

type Plan = GoalsResult["plans"][number];

// A plan against the usual one, in the 3 things the coach compares.
function against(p: Plan, usual: Plan): string {
  const win = pointsBetween(p.measures.win, usual.measures.win);
  const key = p.measures.key_minutes - usual.measures.key_minutes;
  const young = p.measures.young_minutes - usual.measures.young_minutes;
  const minutes = (n: number) => (n === 0 ? "the same minutes" : `${Math.abs(n)} minutes ${n > 0 ? "more" : "less"}`);
  return `Against the usual plan: the key players together play ${minutes(key)}, the young ${minutes(young)}, and the win chance is ${win === 0 ? "the same" : `${Math.abs(win).toFixed(1)} points ${win > 0 ? "higher" : "lower"}`}.`;
}

// What matters tonight, in the Strategy tab. The coach compares 3 goals in pairs, and the answers rank up to 8 plans.
export function PlanGoals({ gameId, shown, dirty, onUse }: { gameId: string; shown: PlanScore; dirty: boolean; onUse: (name: string, score: PlanScore) => void }) {
  const { team } = useReplay();
  const [pairs, setPairs] = useState([1, 3, 1]);
  const req = { pairs: PAIRS.map(([a, b], i) => ({ a, b, value: toValue(pairs[i]!) })), locks: shown.request.locks, profile: shown.request.profile };
  const goals = useResource(() => postGoals(team.id, gameId, req), [team.id, gameId, JSON.stringify(req)]);
  return (
    <Await r={goals} what="the plans" slowNote="The app is making up to 8 plans.">
      {(g) => <Goals g={g} pending={goals.status === "loading"} shown={shown} dirty={dirty} pairs={pairs} setPairs={setPairs} onUse={onUse} />}
    </Await>
  );
}

function Goals({ g, pending, shown, dirty, pairs, setPairs, onUse }: { g: GoalsResult; pending: boolean; shown: PlanScore; dirty: boolean; pairs: number[]; setPairs: (p: number[]) => void; onUse: (name: string, score: PlanScore) => void }) {
  const names = new Map(g.plans.flatMap((p) => p.score.result.players.map((x) => [x.player_id, x.name] as const)));
  const list = (ids: string[]) => nameList(ids.map((id) => lastName(names.get(id) ?? "")).filter(Boolean)) || "nobody";
  const step = steps(g);
  const best = g.plans[0]!;
  const inUse = minuteChanges(best.score, shown).length === 0;
  const usual = g.plans.find((p) => p.name === "Usual plan");
  return (
    <div className="hub-strategy">
      <section className="board" aria-labelledby="goals-h">
        <header>
          <h2 id="goals-h">What matters tonight?</h2>
        </header>
        <p className="dim plan-small">Move each line to the side that matters more to you. The middle means the same.</p>
        <div className="goal-pairs">
          {PAIRS.map(([a, b], i) => (
            <label key={a + b}>
              <span className="goal-ends">
                <b>
                  {GOAL_LABEL[a]}
                  <small>{step[a]}</small>
                </b>
                <b>
                  {GOAL_LABEL[b]}
                  <small>{step[b]}</small>
                </b>
              </span>
              <input
                type="range"
                min={-8}
                max={8}
                value={-pairs[i]!}
                aria-label={`${GOAL_LABEL[a]} (${step[a]}) against ${GOAL_LABEL[b]} (${step[b]})`}
                aria-valuetext={describePair(GOAL_LABEL[a], GOAL_LABEL[b], pairs[i]!)}
                onChange={(e) => setPairs(pairs.map((x, j) => (j === i ? -Number(e.target.value) : x)))}
              />
              <span className="faint">{describePair(GOAL_LABEL[a], GOAL_LABEL[b], pairs[i]!)}</span>
            </label>
          ))}
        </div>
        <div role="status">
          {pending ? (
            <p className="dim plan-small plan-result">Reading your answers.</p>
          ) : g.consistent ? (
            <p className="dim plan-small plan-result">
              So for you:{" "}
              <Src k="goals">
                winning counts {pct(g.weights.win)}, rest {pct(g.weights.rest)}, the young {pct(g.weights.young)}
              </Src>
              .
            </p>
          ) : (
            <div className="plan-card pending">
              <h3>
                <Term k="cr">Your answers contradict each other</Term>
              </h3>
              <p>The app cannot choose a plan until they fit together.</p>
              <button className="btn small" onClick={() => setPairs(agreeing(g))}>
                Fix them for me
              </button>
            </div>
          )}
        </div>
      </section>
      <section className="board" aria-labelledby="choices-h">
        <header>
          <h2 id="choices-h">{pending ? "Looking for your best plan" : g.consistent ? `Best for you: ${planLabel(best.name)}` : "Fix your answers to see the best plan"}</h2>
        </header>
        {dirty && <p className="note-stale">These plans do not count your last changes yet. Press Update the plan first.</p>}
        {!pending && g.consistent && (
          <div className="plan-best">
            <p>{best === usual ? "The usual plan fits what you want tonight." : usual ? against(best, usual) : null}</p>
            {inUse ? (
              <span className="badge ok">Your plan has these minutes</span>
            ) : (
              <button className="btn primary" onClick={() => onUse(planLabel(best.name), best.score)}>
                Use this plan
              </button>
            )}
          </div>
        )}
        <div className="scroll">
          <table className="table fold">
            <thead>
              <tr>
                <th>Plan</th>
                <th className="r">
                  <Src k="winPlan">Win chance</Src>
                </th>
                <th className="r">Key players</th>
                <th className="r">Young players</th>
                <th className="r">
                  <Src k="goals">Fit for you</Src>
                </th>
                <th>
                  <span className="sr-only">Use</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {g.plans.map((p, i) => (
                <tr key={p.name} className={p.beaten_by ? "muted" : undefined}>
                  <td>
                    <span className={i === 0 && g.consistent ? "name mint" : "name"}>{planLabel(p.name)}</span>
                    {p.beaten_by && <div className="sub">{planLabel(p.beaten_by)}: as good or better in everything</div>}
                  </td>
                  <td className="r num" data-label="Win chance">{pct(p.measures.win, 1)}</td>
                  <td className="r num" data-label="Key players">{p.measures.key_minutes} min</td>
                  <td className="r num" data-label="Young players">{p.measures.young_minutes} min</td>
                  <td className="r num" data-label="Fit for you">{g.consistent ? `${Math.round(p.points * 100)} of 100` : "-"}</td>
                  <td className="r">
                    <button className="btn small" onClick={() => onUse(planLabel(p.name), p.score)} aria-label={`Use the plan ${planLabel(p.name)}`}>
                      Use
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="faint" style={{ fontSize: 13, marginTop: 8 }}>
          Minutes are the sum of the group. Key players: {list(g.key_players)}. Young, 23 or less: {list(g.young_players)}.
        </p>
      </section>
    </div>
  );
}
