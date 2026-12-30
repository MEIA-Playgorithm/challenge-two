import { useState } from "react";
import { postGoals, type Goal, type GoalsResult, type PlanScore, type PlanRequest } from "../api";
import { Await, Src, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { lastName, pct } from "../lib/format";
import { useReplay } from "../state/replay";

const PAIRS: [Goal, Goal][] = [
  ["win", "rest"],
  ["win", "young"],
  ["rest", "young"],
];
const GOAL_LABEL: Record<Goal, string> = { win: "Win tonight", rest: "Rest key players", young: "Play the young" };

const SHORT_LABEL: Record<Goal, string> = { win: "Win", rest: "Rest", young: "Young" };

const toValue = (v: number) => (v >= 0 ? v + 1 : 1 / (1 - v)); // slider (-8 to 8) to AHP judgment (1/9 to 9)

const toSlider = (ratio: number) => (ratio >= 1 ? Math.min(9, Math.round(ratio)) - 1 : 1 - Math.min(9, Math.round(1 / ratio)));

// The closest answers that agree: each pair becomes the ratio of the 2 weights that the AHP found.
const agreeing = (g: GoalsResult) => PAIRS.map(([a, b]) => toSlider(g.weights[a] / g.weights[b]));

// What each goal can gain in this game: the step from the worst to the best plan.
function steps(g: GoalsResult): Record<Goal, string> {
  return {
    win: `${((g.best.win - g.worst.win) * 100).toFixed(1)} points of win chance`,
    rest: `${g.worst.key_minutes - g.best.key_minutes} minutes of rest`,
    young: `${g.best.young_minutes - g.worst.young_minutes} minutes for young players`,
  };
}

function describe(a: Goal, b: Goal, v: number) {
  if (v === 0) return "the same";
  return v > 0 ? `${GOAL_LABEL[a]} ${v + 1} times` : `${GOAL_LABEL[b]} ${1 - v} times`;
}

// The Goals view of the Strategy tab. The coach compares 3 goals in pairs, the AHP weighs them, and the plans of the
// genetic algorithm are the alternatives.
export function PlanGoals({ gameId, request, onUse }: { gameId: string; request: PlanRequest; onUse: (name: string, score: PlanScore) => void }) {
  const { team } = useReplay();
  const [pairs, setPairs] = useState([1, 3, 1]);
  const req = { pairs: PAIRS.map(([a, b], i) => ({ a, b, value: toValue(pairs[i]!) })), locks: request.locks, profile: request.profile };
  const goals = useResource(() => postGoals(team.id, gameId, req), [team.id, gameId, JSON.stringify(req)]);
  return (
    <Await r={goals} what="the plans" slowNote="The genetic algorithm makes 8 plans.">
      {(g) => <Goals g={g} pairs={pairs} setPairs={setPairs} onUse={onUse} />}
    </Await>
  );
}

function Goals({ g, pairs, setPairs, onUse }: { g: GoalsResult; pairs: number[]; setPairs: (p: number[]) => void; onUse: (name: string, score: PlanScore) => void }) {
  const names = new Map(g.plans.flatMap((p) => p.score.result.players.map((x) => [x.player_id, x.name] as const)));
  const list = (ids: string[]) => ids.map((id) => lastName(names.get(id) ?? "")).filter(Boolean).join(", ") || "none";
  const step = steps(g);
  const best = g.plans[0]!;
  return (
    <div className="hub-strategy">
      <section className="board" aria-labelledby="goals-h">
        <header>
          <h2 id="goals-h">What matters tonight?</h2>
        </header>
        <p className="dim" style={{ fontSize: 14 }}>
          Compare what this game can give, in pairs (<Term k="ahp">AHP</Term>). The centre means equal.
        </p>
        <div className="goal-pairs">
          {PAIRS.map(([a, b], i) => (
            <label key={a + b}>
              <span className="goal-ends">
                <b>{step[a]}</b>
                <b>{step[b]}</b>
              </span>
              <input
                type="range"
                min={-8}
                max={8}
                value={-pairs[i]!}
                aria-label={`${step[a]} against ${step[b]}`}
                aria-valuetext={describe(a, b, pairs[i]!)}
                onChange={(e) => setPairs(pairs.map((x, j) => (j === i ? -Number(e.target.value) : x)))}
              />
              <span className="faint">More important: {describe(a, b, pairs[i]!)}</span>
            </label>
          ))}
        </div>
        <div className="weights" style={{ marginTop: 10 }} aria-label="Weights of the goals">
          {(["win", "rest", "young"] as const).map((k) => (
            <div key={k}>
              <span>{SHORT_LABEL[k]}</span>
              <span className="track">
                <span style={{ width: `${g.weights[k] * 100}%` }} />
              </span>
              <span className="num r">
                <Src k="goals">{pct(g.weights[k])}</Src>
              </span>
            </div>
          ))}
        </div>
        <p style={{ fontSize: 13, marginTop: 8 }} className={g.consistent ? "dim" : "ball"} role="status">
          <Term k="cr">Consistency ratio</Term> {g.cr.toFixed(3)}: {g.consistent ? "your answers agree." : "0.1 or more, so your answers contradict each other."}{" "}
          {!g.consistent && (
            <button className="btn small" onClick={() => setPairs(agreeing(g))}>
              Make them agree
            </button>
          )}
        </p>
      </section>
      <section className="board" aria-labelledby="choices-h">
        <header>
          <h2 id="choices-h">{g.consistent ? `For you: ${best.name}` : "Your answers contradict each other"}</h2>
        </header>
        <div className="scroll">
          <table className="table fold">
            <thead>
              <tr>
                <th>Plan</th>
                <th className="r">
                  <Src k="winPlan">Win chance</Src>
                </th>
                <th className="r">Key players</th>
                <th className="r">Young</th>
                <th className="r">
                  <Src k="goals">Score</Src>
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
                    <span className="name">{p.name}</span>
                    {i === 0 && g.consistent && <span className="badge ok" style={{ marginLeft: 6 }}>Best for you</span>}
                    {p.beaten_by && <div className="sub">Never better than {p.beaten_by}</div>}
                  </td>
                  <td className="r num" data-label="Win chance">{pct(p.measures.win, 1)}</td>
                  <td className="r num" data-label="Key players">{p.measures.key_minutes} min</td>
                  <td className="r num" data-label="Young">{p.measures.young_minutes} min</td>
                  <td className="r num" data-label="Score">{g.consistent ? Math.round(p.points * 100) : "-"}</td>
                  <td className="r">
                    <button className="btn small" onClick={() => onUse(p.name, p.score)} aria-label={`Use the plan ${p.name}`}>
                      Use
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="faint" style={{ fontSize: 13, marginTop: 8 }}>
          Key players: {list(g.key_players)}. Young, 23 or less: {list(g.young_players)}. Each goal goes from 0 for the worst plan to 100 for the best, and your weights add them up.
        </p>
      </section>
    </div>
  );
}
