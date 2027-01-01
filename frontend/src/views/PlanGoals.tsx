import { useState } from "react";
import { postGoals, type Goal, type GoalsResult, type PlanScore } from "../api";
import { FIRST_PAIRS, GOAL_CHOICES, GOAL_PAIRS, goalsRequest } from "../lib/requests";
import { describePair } from "../components/PlanControls";
import { PlanTabFrame } from "../components/Frame";
import { Await, Src, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { nameList, pct, shortNames, signed } from "../lib/format";
import { useReplay } from "../state/replay";
import { minuteChanges, pointsBetween } from "./planText";

const GOAL_LABEL: Record<Goal, string> = { win: "Win tonight", rest: "Rest my key players", young: "Play the young" };

// The names of the backend say how each plan is built. A new name shows as it is.
const PLAN_NAME: Record<string, string> = {
  "Short rotation": "8 players",
  "Usual plan": "10 players",
  "Deep rotation": "12 players",
  "Short rotation, at most 32": "8 players, 32 min at most",
  "At most 32 minutes": "10 players, 32 min at most",
  "At most 28 minutes": "10 players, 28 min at most",
  "Deep rotation, at most 28": "12 players, 28 min at most",
  "Young players first": "Young players first",
};
const planLabel = (name: string) => PLAN_NAME[name] ?? name;

const toSlider = (ratio: number) => (ratio >= 1 ? Math.min(9, Math.round(ratio)) - 1 : 1 - Math.min(9, Math.round(1 / ratio)));

// The closest answers that agree: each pair becomes the ratio of the 2 weights that the answers give.
const agreeing = (g: GoalsResult) => GOAL_PAIRS.map(([a, b]) => toSlider(g.weights[a] / g.weights[b]));

// What each goal can gain in this game: the step from the worst to the best plan. The coach compares these steps.
function steps(g: GoalsResult): Record<Goal, string> {
  return {
    win: `${pointsBetween(g.best.win, g.worst.win).toFixed(1)} points of win chance`,
    rest: `${g.worst.key_minutes - g.best.key_minutes} min less for key players`,
    young: `${g.best.young_minutes - g.worst.young_minutes} min more for the young`,
  };
}

type Plan = GoalsResult["plans"][number];

// The best plan for these answers against the plan in use: what it gives, what it costs and whose minutes move. The
// minutes of a group are the sum of the minutes of its players in each plan.
function Answer({ best, shown, keys, young, name, dirty, equal, onUse }: { best: Plan; shown: PlanScore; keys: string[]; young: string[] | null; name: (id: string) => string; dirty: boolean; equal: string | null; onUse: (label: string, score: PlanScore) => void }) {
  const moved = minuteChanges(best.score, shown);
  const total = (s: PlanScore, ids: string[]) => (s.result.plan?.minutes ?? []).reduce((sum, m) => sum + (ids.includes(m.player_id) ? m.minutes : 0), 0);
  const min = (ids: string[]): [string, string] => [String(total(shown, ids)), `${total(best.score, ids)} min`];
  const rows: [string, [string, string]][] = [
    ["Win chance", [shown.win_probability === null ? "" : pct(shown.win_probability, 1), pct(best.measures.win, 1)]],
    ["Key players", min(keys)],
    ...(young ? [["Young players", min(young)] as [string, [string, string]]] : []),
  ];
  return (
    <div className="goal-answer">
      <h3>
        {moved.length ? "Best for you: " : "In use, and the best for you: "}
        {planLabel(best.name)}
      </h3>
      {equal && <p className="faint">{equal} is almost equal.</p>}
      <dl>
        {rows.map(([label, [now, next]]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className="num">
              {moved.length > 0 && now && !next.startsWith(`${now} `) && now !== next && (
                <>
                  <span>{now}</span> <i aria-hidden="true">→</i> <span className="sr-only">to</span>
                </>
              )}{" "}
              <b>{next}</b>
            </dd>
          </div>
        ))}
      </dl>
      {moved.length > 0 && (
        <>
          <p className="goal-moves">
            {moved.map((m) => (
              <span key={m.id}>
                {name(m.id)} <b className="num">{signed(m.change, 0)}</b>
              </span>
            ))}
          </p>
          <button className="btn primary" disabled={dirty} onClick={() => onUse(planLabel(best.name), best.score)}>
            Use this plan
          </button>
        </>
      )}
    </div>
  );
}

// What matters tonight, in the Strategy tab. The coach compares 3 goals in pairs, and the answers rank up to 8 plans.
export function PlanGoals({ gameId, shown, dirty, onUse }: { gameId: string; shown: PlanScore; dirty: boolean; onUse: (name: string, score: PlanScore) => void }) {
  const { team } = useReplay();
  const [pairs, setPairs] = useState(FIRST_PAIRS);
  const req = goalsRequest(shown.request, pairs);
  const goals = useResource(() => postGoals(team.id, gameId, req), [team.id, gameId, JSON.stringify(req)]);
  return (
    <Await r={goals} what="the plans" slowNote="The app is making up to 8 plans." frame={<PlanTabFrame tab="strategy" />}>
      {(g) => <Goals g={g} pending={goals.status === "loading"} shown={shown} dirty={dirty} pairs={pairs} setPairs={setPairs} onUse={onUse} />}
    </Await>
  );
}

function Goals({ g, pending, shown, dirty, pairs, setPairs, onUse }: { g: GoalsResult; pending: boolean; shown: PlanScore; dirty: boolean; pairs: number[]; setPairs: (p: number[]) => void; onUse: (name: string, score: PlanScore) => void }) {
  const names = shortNames(shown.result.players);
  const list = (ids: string[]) => nameList(ids.map((id) => names.get(id) ?? "").filter(Boolean)) || "nobody";
  const step = steps(g);
  const noYoung = g.young_players.length === 0;
  const goals = (["win", "rest", "young"] as const).filter((k) => k !== "young" || !noYoung);
  const best = g.plans[0]!;
  const second = g.plans[1];
  // The coach wants to win, and the plan in use is under 1 point from the best win chance.
  const asGood = String(pairs) === String(GOAL_CHOICES.win) && shown.win_probability !== null && Math.max(...g.plans.map((p) => p.measures.win ?? 0)) - shown.win_probability < 0.01;
  // With nobody young, the other 2 goals share the whole.
  const share = (k: Goal) => g.weights[k] / goals.reduce((sum, x) => sum + g.weights[x], 0);
  const level = !asGood && second && best.points - second.points < 0.03; // 1 or 2 of 100 is no real difference
  return (
    <div className="hub-strategy">
      <section className="board" aria-labelledby="goals-h">
        <header>
          <h2 id="goals-h">What matters tonight?</h2>
        </header>
        <div className="goal-choice" role="group" aria-label="What matters tonight">
          {goals.map((k) => (
            <button key={k} aria-pressed={String(pairs) === String(GOAL_CHOICES[k])} onClick={() => setPairs(GOAL_CHOICES[k])}>
              <b>{GOAL_LABEL[k]}</b>
              <small>{k === "win" ? "The best win chance" : `Up to ${step[k]}`}</small>
            </button>
          ))}
        </div>
        {noYoung && <p className="faint plan-small">Nobody in this team is 23 or younger.</p>}
        <details className="goal-exact">
        <summary>Set it exactly</summary>
        <p className="dim plan-small">Move each line to the side that matters more to you. The middle means the same.</p>
        <div className="goal-pairs">
          {GOAL_PAIRS.map(([a, b], i) => (noYoung && b === "young" ? null : (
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
          )))}
        </div>
        {g.consistent && !pending && (
          <>
            <div className="weights-bar" aria-hidden="true">
              {goals.map((k) => (
                <span key={k} style={{ flexGrow: share(k) }}>
                  <i />
                  {{ win: "Win", rest: "Rest", young: "Young" }[k]}
                </span>
              ))}
            </div>
            <p className="dim plan-small plan-result">
              So for you:{" "}
              <Src k="goals">
                winning counts {pct(share("win"))}, rest {pct(share("rest"))}{noYoung ? "" : `, the young ${pct(g.weights.young)}`}
              </Src>
              .
            </p>
          </>
        )}
        </details>
        <div role="status">
          {pending ? (
            <p className="dim plan-small plan-result">Reading your answers.</p>
          ) : !g.consistent ? (
            <div className="plan-card pending">
              <h3>
                <Term k="cr">Your answers contradict each other</Term>
              </h3>
              <p>The app cannot choose a plan until they fit together.</p>
              <button className="btn small" onClick={() => setPairs(agreeing(g))}>
                Fix them for me
              </button>
            </div>
          ) : asGood ? (
            <div className="goal-answer">
              <h3>Your plan is as good as any</h3>
              <p className="dim">No other plan here gives a clearly better win chance.</p>
            </div>
          ) : (
            <Answer best={best} shown={shown} keys={g.key_players} young={noYoung ? null : g.young_players} name={(id) => names.get(id) ?? id} dirty={dirty} equal={level ? planLabel(second.name) : null} onUse={onUse} />
          )}
        </div>
      </section>
      <section className="board" aria-labelledby="choices-h">
        <header>
          <h2 id="choices-h">{pending ? "Looking for your best plan" : g.consistent ? "Every plan, the best for you first" : "Fix your answers to see the best plan"}</h2>
        </header>
        {dirty && <p className="note-stale">These plans do not count your last changes yet. Press Update the plan first.</p>}
        <div className="scroll">
          <table className="table fold">
            <thead>
              <tr>
                <th>Plan</th>
                <th className="r">
                  <Src k="winPlan">Win chance</Src>
                </th>
                <th className="r">Key players</th>
                {!noYoung && <th className="r">Young players</th>}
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
                    {p.beaten_by && <div className="sub help">{planLabel(p.beaten_by)}: as good or better in everything</div>}
                  </td>
                  <td className="r num" data-label="Win chance">{pct(p.measures.win, 1)}</td>
                  <td className="r num" data-label="Key players">{p.measures.key_minutes} min</td>
                  {!noYoung && <td className="r num" data-label="Young players">{p.measures.young_minutes} min</td>}
                  <td className="r num" data-label="Fit for you">{g.consistent ? <><span className="mins fit" aria-hidden="true"><span style={{ width: `${p.points * 100}%` }} /></span><span className="sr-only">{i + 1} of {g.plans.length}</span></> : "-"}</td>
                  <td className="r">
                    <button
                      className="btn small in-use"
                      disabled={minuteChanges(p.score, shown).length === 0}
                      onClick={() => onUse(planLabel(p.name), p.score)}
                      aria-label={minuteChanges(p.score, shown).length ? `Use the plan ${planLabel(p.name)}` : `${planLabel(p.name)}: in use`}
                    >
                      {minuteChanges(p.score, shown).length ? "Use" : "In use"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="dim" style={{ fontSize: 13, marginTop: 10 }}>
          The minutes are added together. <b>Key players:</b> {list(g.key_players)}.{!noYoung && <> <b>Young players</b>, 23 years or less: {list(g.young_players)}.</>}
        </p>
      </section>
    </div>
  );
}
