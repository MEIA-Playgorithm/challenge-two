import { useSearchParams } from "react-router-dom";
import { getCloseGames, getEvaluation, type CloseGames, type Difference, type Evaluation } from "../api";
import { PolicyComparison } from "../components/PolicyComparison";
import { HeadAndCards } from "../components/Frame";
import { Await, Segmented, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { longDay, pct, season, signed } from "../lib/format";
import { SeasonGate } from "../state/replay";
import { ModelTonight } from "./ModelTonight";
import { MODEL_LABEL, TARGET_NAME } from "../lib/models";

// The models that change a plan or its win chance. The others are comparisons.
const PLAN_MODELS = ["game_result", "player_performance", "starting_fives"];
const REAL_MINUTES = "real_minutes";

const VIEWS = [
  { value: "results", label: "Results" },
  { value: "ranges", label: "Ranges" },
  { value: "settings", label: "Other settings" },
  { value: "policies", label: "Substitutions" },
  { value: "tonight", label: "Tonight's plan" },
] as const;
type View = (typeof VIEWS)[number]["value"];
const SETTING_NAME: Record<string, string> = {
  "weight of rebounds_total": "Weight of a rebound",
  "weight of assists": "Weight of an assist",
  off_position_fit: "Fit in another position",
  starter_bonus: "Bonus of a starter",
  minutes_change_cost: "Cost of a change",
  persistence: "Game context stays",
  substitution_cost: "Cost of a substitution",
  fatigue: "Fatigue",
  order_bonus: "Usual order bonus",
};

// The scores of the decisions on real games. Page: Models (Decisions).
export function ModelDecisions() {
  const r = useResource(getEvaluation, []);
  const close = useResource(getCloseGames, []).data;
  const [params, setParams] = useSearchParams();
  const view = VIEWS.find((v) => v.value === params.get("view"))?.value ?? "results";
  const setView = (v: View) =>
    setParams(
      (p) => {
        p.set("view", v);
        return p;
      },
      { replace: true },
    );
  return (
    <Await r={r} what="the evaluation of the decisions" frame={<HeadAndCards tall={102} />}>
      {(e) => (
        <>
          <Answer e={e} close={close} view={view} setView={setView} />
          {view === "results" && (
            <div className="settings-grid fill">
              <Plans e={e} close={close} />
              <Solvers e={e} />
            </div>
          )}
          {view === "ranges" && (
            <div className="settings-grid fill">
              <Ranges ranges={e.ranges} />
              <Spreads spreads={e.spreads} />
            </div>
          )}
          {view === "settings" && (
            <div className="settings-grid dense fill">
              <PlanSettings s={e.sensitivity} />
              <OrderSettings s={e.sensitivity} />
            </div>
          )}
          {view === "tonight" && (
            <SeasonGate>
              <ModelTonight />
            </SeasonGate>
          )}
          {view === "policies" && <PolicyComparison p={e.policies} />}
        </>
      )}
    </Await>
  );
}

// In a decided game the coach rests his best players and the plan does not, so only the close games are a fair test.
const CLOSE = "within 5 points";
const DECIDED = "15 points or more";
const groupOf = (close: CloseGames | null, name: string) => close?.groups.find((g) => g.name === name);

function Answer({ e, close, view, setView }: { e: Evaluation; close: CloseGames | null; view: View; setView: (v: View) => void }) {
  // The fair comparison: the plan and the coach choose from the same players.
  const fair = e.plans.find((p) => p.same_players);
  const real = fair?.comparisons.find((c) => c.name === REAL_MINUTES);
  const near = groupOf(close, CLOSE);
  return (
    <section className="answer">
      <div>
        {view !== "results" ? (
          <h1>{headline(e, view)}</h1>
        ) : near ? (
          <h1>
            {verdict(near.gain)} in <Src k="evaluation">{near.games} close games</Src>, with the same players.
          </h1>
        ) : fair && real && (
          <h1>
            {verdict(real.difference)} in <Src k="evaluation">{fair.games} real games</Src>, with the same players.
          </h1>
        )}
        {view === "results" && <p className="sub keep">
          Production is points, rebounds and assists. We planned real games of {season(e.season)} with the forecasts of the day before, then counted what each player really did. It is a what-if, not a proof.
        </p>}
      </div>
      <div className="actions">
        <Segmented label="Decisions view" value={view} onChange={setView} options={[...VIEWS]} />
      </div>
    </section>
  );
}

// The answer of each other view, from the same evaluation.
function headline(e: Evaluation, view: Exclude<View, "results">): string {
  if (view === "ranges") {
    const held = e.ranges.map((r) => r.coverage);
    return `The 80% ranges held ${pct(Math.min(...held))} to ${pct(Math.max(...held))} of the real results.`;
  }
  if (view === "settings") return `Another setting moves at most ${Math.max(...e.sensitivity.plans.map((p) => p.minutes_moved)).toFixed(1)} of the 240 minutes, on average.`;
  if (view === "policies") {
    const [exact, fixed] = ["mdp", "fixed"].map((name) => e.policies.policies.find((p) => p.name === name));
    return exact && fixed ? `The substitution order changes little: a fixed order comes within ${(((exact.expected - fixed.expected) / exact.expected) * 100).toFixed(2)}%.` : "Does the substitution order matter?";
  }
  return "Is the plan of tonight better than a simple one?";
}

// An interval that holds 0 shows no clear difference, whatever the mean is.
function verdict({ mean, low, high }: Difference) {
  const size = <b>{Math.abs(mean).toFixed(1)}</b>;
  if (low > 0) return <>The plan gives {size} more production than the real coach</>;
  if (high < 0) return <>The plan gives {size} less production than the real coach</>;
  return <>The plan does about as well as the real coach</>;
}

const interval = (d: Difference, digits = 1) => `${signed(d.mean, digits)} (${signed(d.low, digits)} to ${signed(d.high, digits)})`;

function Plans({ e: { plans, prior_checks, sensitivity, created, model_versions }, close }: { e: Evaluation; close: CloseGames | null }) {
  const [near, decided] = [groupOf(close, CLOSE), groupOf(close, DECIDED)];
  const [fair, blind] = [true, false].map((same) => plans.find((p) => p.same_players === same));
  if (!fair || !blind) return null;
  const weight = (stat: string) => sensitivity.plans.find((p) => p.setting === `weight of ${stat}`)?.used;
  const [rebound, assist] = [weight("rebounds_total"), weight("assists")];
  const early = blind.comparisons.find((c) => c.name === REAL_MINUTES)?.difference;
  return (
    <section className="board">
      <header>
        <h2>Who shares the minutes best?</h2>
        <span className="note caveat">The plan (genetic algorithm) minus each other way. Above 0, the plan is better.</span>
      </header>
      <table className="table fold">
        <thead>
          <tr>
            <th>Against</th>
            <th className="r">Same players</th>
            <th className="r">Games ahead</th>
            <th className="r">With day-before news</th>
          </tr>
        </thead>
        <tbody>
          {fair.comparisons.map((c) => {
            const other = blind.comparisons.find((b) => b.name === c.name);
            return (
              <tr key={c.name}>
                <td>{c.name === REAL_MINUTES ? "Coach's real minutes" : c.name}</td>
                <td className="r num" data-label="Same players">
                  <Src k="evaluation" cell>
                    {interval(c.difference)}
                  </Src>
                </td>
                <td className="r num" data-label="Games ahead">{pct(c.ahead)}</td>
                <td className="r num" data-label="Day-before news">{other ? interval(other.difference) : "n/a"}</td>
              </tr>
            );
          })}
          {near && (
            <tr>
              <td>Coach, in {near.games} close games</td>
              <td className="r num" data-label="Same players">
                <Src k="evaluation" cell>
                  {interval(near.gain)}
                </Src>
              </td>
              <td className="r num" data-label="Games ahead">{pct(near.ahead)}</td>
              <td className="r num faint" data-label="Day-before news">not tested</td>
            </tr>
          )}
        </tbody>
      </table>
      {near && decided && (
        <p className="board-note">
          <b>The close games, {near.name}, are the fair test.</b> In games decided by {decided.name} the gain is {interval(decided.gain)}, but there the coach also rests his best players.
        </p>
      )}
      <p className="board-note">
        {early && early.high < 0 ? "Late news matters. " : ""}With only the news of the day before, {pct(blind.absent_share)} of the minutes of the plan go to players who then did not play.
      </p>
      <details className="trust-how">
        <summary>How we counted</summary>
      <p className="faint board-note">
        Production for each game{rebound && assist ? `: points + ${rebound} x rebounds + ${assist} x assists` : ""} (a plan: {fair.value.toFixed(0)}). In brackets, the 95% interval.
      </p>
      <p className="faint board-note">
        &quot;Best 5 play most&quot; gives the starters up to 36 minutes. The test cannot see that they get tired, so it helps this rule. The rule also uses the starters of our plan. With starters chosen by production alone, it is about as good as the plan. The rate of each player holds 10 minutes of his forecast. Against the coach,{" "}
        {prior_checks.map((c) => `${c.prior_minutes} minutes give ${interval(c.difference)}`).join(" and ")}.
      </p>
      <p className="faint board-note">
        Run on {longDay(created)} with{" "}
        {PLAN_MODELS.filter((name) => name in model_versions)
          .map((name) => `${MODEL_LABEL[name]} version ${model_versions[name]}`)
          .join(", ")}
        .
      </p>
      </details>
    </section>
  );
}

const amount = (v: number) => String(+v.toFixed(3));

function PlanSettings({ s }: { s: Evaluation["sensitivity"] }) {
  return (
    <section className="board">
      <header>
        <h2>Does the plan depend on our settings?</h2>
        <span className="note">Sensitivity of the genetic algorithm, {s.games} games</span>
      </header>
      <table className="table fold">
        <thead>
          <tr>
            <th>Setting</th>
            <th className="r">Used → tried</th>
            <th className="r">Minutes moved</th>
            <th className="r">Starters changed</th>
            <th className="r">Production</th>
          </tr>
        </thead>
        <tbody>
          {s.plans.map((p) => (
            <tr key={`${p.setting} ${p.value}`}>
              <td>{SETTING_NAME[p.setting] ?? p.setting}</td>
              <td className="r num" data-label="Used → tried">
                {amount(p.used)} → {amount(p.value)}
              </td>
              <td className="r num" data-label="Minutes that move">
                <Src k="evaluation" cell>
                  {p.minutes_moved.toFixed(1)}
                </Src>{" "}
                <span className="faint">of 240</span>
              </td>
              <td className="r num" data-label="Starters that change">
                {p.starters_changed.toFixed(1)} <span className="faint">of 5</span>
              </td>
              <td className="r num" data-label="Production">{interval(p.difference)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="faint board-note">
        People chose these settings by hand. Each row changes 1 of them and plans the same games again. Cost of a change: how much the plan pays to leave the usual minutes. Minutes and starters are means. Production is the new plan minus the plan of the app, with the real production of the players and the 95% interval.
      </p>
    </section>
  );
}

function OrderSettings({ s }: { s: Evaluation["sensitivity"] }) {
  return (
    <section className="board">
      <header>
        <h2>And the substitutions?</h2>
        <span className="note">Sensitivity of the Markov decision process (MDP)</span>
      </header>
      <table className="table fold">
        <thead>
          <tr>
            <th>Setting</th>
            <th className="r">Used → tried</th>
            <th className="r">Over a fixed order</th>
            <th className="r">Over the best of each block</th>
          </tr>
        </thead>
        <tbody>
          {s.orders.map((o) => (
            <tr key={`${o.setting} ${o.value}`}>
              <td>{SETTING_NAME[o.setting] ?? o.setting}</td>
              <td className="r num" data-label="Used → tried">
                {amount(o.used)} → {amount(o.value)}
              </td>
              <td className="r num" data-label="Over a fixed order">{signed(o.fixed_gain, 2)}%</td>
              <td className="r num" data-label="Over the best of each block">{signed(o.greedy_gain, 2)}%</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="faint board-note">
        No data of the project gives the true chance that the context stays, or the true fatigue. The gain is a value that the model expects, not a real result. A context chance of 0.333 means no memory. Fatigue counts for each block in a row.
      </p>
    </section>
  );
}

function Solvers({ e: { search, orders, goals } }: { e: Evaluation }) {
  return (
    <section className="board" tabIndex={0} aria-label="Do we need the smart methods?">
      <header>
        <h2>Do we need the smart methods?</h2>
        <span className="note">Genetic algorithm and Markov decision process (MDP)</span>
      </header>
      <p className="trust-lead">
        The search {search.mean_gap < 0.05 ? "finds the best plan, or one just as good" : `stays ${search.mean_gap.toFixed(1)}% below the best plan`}.{" "}
        {Math.abs(orders.fixed_gain.mean) < 1 && Math.abs(orders.greedy_gain.mean) < 1 ? "A smart substitution order gains less than 1% over a simple one." : "A smart substitution order changes the value of the game."}
      </p>
      <table className="table">
        <tbody>
          <tr>
            <td>
              Genetic algorithm, below the exact best plan
              <div className="sub">
                Worst of {search.plans} plans {search.worst_gap.toFixed(2)}%. Exact best plan found in {pct(search.exact_share)}.
              </div>
            </td>
            <td className="r num">
              <Src k="evaluation" cell>
                {search.mean_gap.toFixed(2)}%
              </Src>
            </td>
          </tr>
          <tr>
            <td>
              Substitution MDP, over a fixed order
              <div className="sub">Same minutes. {pct(orders.choice_share)} of the moments have 2 or more lineups to choose from.</div>
            </td>
            <td className="r num">{interval(orders.fixed_gain, 2)}%</td>
          </tr>
          <tr>
            <td>
              Substitution MDP, over the best lineup of each block
              <div className="sub">The simple order looks at 1 block at a time.</div>
            </td>
            <td className="r num">{interval(orders.greedy_gain, 2)}%</td>
          </tr>
          <tr>
            <td>
              Next games MDP, chance of {goals.target} wins in {goals.games}
              <div className="sub">
                Push the closest games: {pct(goals.closest_game, 1)}. Push the first games: {pct(goals.game_by_game, 1)}.
              </div>
            </td>
            <td className="r num">{pct(goals.mdp, 1)}</td>
          </tr>
        </tbody>
      </table>
      <p className="faint board-note">The MDP rows are values that the model expects, not real results.</p>
    </section>
  );
}

function Ranges({ ranges }: { ranges: Evaluation["ranges"] }) {
  const seasons = [...new Set(ranges.map((r) => r.season))];
  const targets = [...new Set(ranges.map((r) => r.target))];
  return (
    <section className="board" tabIndex={0} aria-label="Does the 80% range hold 80%?">
      <header>
        <h2>Does the 80% range hold 80%?</h2>
        <span className="note">Real results of the players inside the range that the app shows (ridge regression)</span>
      </header>
      <table className="table">
        <thead>
          <tr>
            <th>Prediction</th>
            {seasons.map((s) => (
              <th key={s} className="r">
                {season(s)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {targets.map((target) => (
            <tr key={target}>
              <td>{TARGET_NAME[target] ?? target}</td>
              {seasons.map((s) => (
                <td key={s} className="r num">
                  {pct(ranges.find((r) => r.season === s && r.target === target)?.coverage ?? 0, 1)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="faint board-note">Close to 80% is right. Higher means that the ranges are a little too wide.</p>
    </section>
  );
}

function Spreads({ spreads }: { spreads: Evaluation["spreads"] }) {
  const seasons = [...new Set(spreads.map((s) => s.season))];
  const shares = [...new Set(spreads.map((s) => s.share))];
  const row = (year: number, share: number, shifted: boolean) => spreads.find((s) => s.season === year && s.share === share && s.strength_shift > 0 === shifted);
  const off = (share: number) => seasons.reduce((sum, s) => sum + (row(s, share, true)?.mae ?? 0), 0) / seasons.length;
  return (
    <section className="board">
      <header>
        <h2>Does the season forecast hold?</h2>
        <span className="note">Teams that ended inside the 90% range of wins (season simulation, 30 teams)</span>
      </header>
      <table className="table">
        <thead>
          <tr>
            <th>Forecast from</th>
            {seasons.map((s) => (
              <th key={s} className="r">
                {season(s)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {shares.map((share) => (
            <tr key={share}>
              <td>
                Game {Math.round(share * 82) + 1} <span className="faint">({off(share).toFixed(1)} wins off on average)</span>
              </td>
              {seasons.map((s) => (
                <td key={s} className="r num">
                  {pct(row(s, share, false)?.coverage ?? 0)} → <b>{pct(row(s, share, true)?.coverage ?? 0)}</b>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="faint board-note">
        Close to 90% is right. Before the arrow: each game counts as independent. After it, in bold and used in the app: each team can also be stronger or weaker than we think, all season. We chose the size of that shift on{" "}
        {season(Math.min(...seasons))}. We saw the later seasons in the same run, so they are a check and not a blind test.
      </p>
    </section>
  );
}
