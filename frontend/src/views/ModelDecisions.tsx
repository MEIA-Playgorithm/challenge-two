import { useSearchParams } from "react-router-dom";
import { getEvaluation, type Difference, type Evaluation } from "../api";
import { PolicyComparison } from "../components/PolicyComparison";
import { Await, Segmented, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { longDay, pct, season, signed } from "../lib/format";
import { MODEL_LABEL, TARGET_NAME } from "../lib/models";

// The models that change a plan or its win chance. The others are comparisons.
const PLAN_MODELS = ["game_result", "player_performance", "starting_fives"];
const REAL_MINUTES = "real_minutes";

const VIEWS = [
  { value: "results", label: "Results" },
  { value: "settings", label: "Settings" },
  { value: "policies", label: "Policies" },
] as const;
type View = (typeof VIEWS)[number]["value"];
const SETTING_NAME: Record<string, string> = {
  "weight of rebounds_total": "Weight of a rebound",
  "weight of assists": "Weight of an assist",
  off_position_fit: "Fit in another position",
  starter_bonus: "Bonus of a starter",
  minutes_change_cost: "Cost of changing the usual minutes",
  persistence: "Chance that the game context stays",
  substitution_cost: "Cost of a substitution",
  fatigue: "Fatigue of each block in a row",
  order_bonus: "Bonus of the usual order",
};

// The scores of the decisions on real games. Page: Models (Decisions).
export function ModelDecisions() {
  const r = useResource(getEvaluation, []);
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
    <Await r={r} what="the evaluation of the decisions">
      {(e) => (
        <>
          <Answer e={e} view={view} setView={setView} />
          {view === "results" && (
            <div className="decisions-grid fill">
              <Plans e={e} />
              <Solvers e={e} />
              <Ranges ranges={e.ranges} />
              <Spreads spreads={e.spreads} />
            </div>
          )}
          {view === "settings" && (
            <div className="settings-grid fill">
              <PlanSettings s={e.sensitivity} />
              <OrderSettings s={e.sensitivity} />
            </div>
          )}
          {view === "policies" && <PolicyComparison p={e.policies} />}
        </>
      )}
    </Await>
  );
}

function Answer({ e, view, setView }: { e: Evaluation; view: View; setView: (v: View) => void }) {
  // The fair comparison: the plan and the coach choose from the same players.
  const fair = e.plans.find((p) => p.same_players);
  const real = fair?.comparisons.find((c) => c.name === REAL_MINUTES);
  return (
    <section className="answer">
      <div>
        {fair && real && (
          <h1>
            {verdict(real.difference)} in <Src k="evaluation">{fair.games} real games</Src>, with the same players.
          </h1>
        )}
        <p className="sub">
          {season(e.season)} season, planned with the forecasts of the day before. Run on {longDay(e.created)} with{" "}
          {PLAN_MODELS.filter((name) => name in e.model_versions)
            .map((name) => `${MODEL_LABEL[name]} version ${e.model_versions[name]}`)
            .join(", ")}
          . It is a what-if: each player keeps his real production per minute.
        </p>
      </div>
      <div className="actions">
        <Segmented label="Decisions view" value={view} onChange={setView} options={[...VIEWS]} />
      </div>
    </section>
  );
}

// An interval that holds 0 shows no clear difference, whatever the mean is.
function verdict({ mean, low, high }: Difference) {
  const size = <b>{Math.abs(mean).toFixed(1)}</b>;
  if (low > 0) return <>The plan is worth {size} more production than the coach&apos;s minutes</>;
  if (high < 0) return <>The plan is worth {size} less production than the coach&apos;s minutes</>;
  return <>The plan and the coach&apos;s minutes show no clear difference</>;
}

const interval = (d: Difference, digits = 1) => `${signed(d.mean, digits)} (${signed(d.low, digits)} to ${signed(d.high, digits)})`;

function Plans({ e: { plans, prior_checks } }: { e: Evaluation }) {
  const [fair, blind] = [true, false].map((same) => plans.find((p) => p.same_players === same));
  if (!fair || !blind) return null;
  return (
    <section className="board">
      <header>
        <h2>The plan against other minutes</h2>
        <span className="note">Genetic algorithm</span>
      </header>
      <table className="table fold">
        <thead>
          <tr>
            <th>Plan minus</th>
            <th className="r">Same players</th>
            <th className="r">Plan ahead</th>
            <th className="r">Day before only</th>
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
                <td className="r num" data-label="Plan ahead">{pct(c.ahead)}</td>
                <td className="r num" data-label="Day before only">{other ? interval(other.difference) : "n/a"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="faint board-note">
        Mean production for each game (a plan: {fair.value.toFixed(0)}), with the 95% interval. &quot;Best 5 play most&quot; gives its starters up to 36 minutes. It ignores tired players, and so does this test. Day before only: the plan knows the injury report and the missed games of the day before,{" "}
        {pct(blind.absent_share)} of its minutes go to players who did not play, and those minutes count 0. The rates hold 10 minutes of forecast. Against the coach,{" "}
        {prior_checks.map((c) => `${c.prior_minutes} give ${interval(c.difference)}`).join(" and ")}.
      </p>
    </section>
  );
}

const amount = (v: number) => String(+v.toFixed(3));

function PlanSettings({ s }: { s: Evaluation["sensitivity"] }) {
  return (
    <section className="board">
      <header>
        <h2>The plan with other settings</h2>
        <span className="note">Genetic algorithm, {s.games} games</span>
      </header>
      <table className="table fold">
        <thead>
          <tr>
            <th>Setting</th>
            <th className="r">Used → tried</th>
            <th className="r">Mean minutes that move</th>
            <th className="r">Mean starters that change</th>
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
        People chose these settings by hand. Each row changes 1 of them and plans the same games again. Production is the new plan minus the plan of the app, with the real production of the players and the 95% interval.
      </p>
    </section>
  );
}

function OrderSettings({ s }: { s: Evaluation["sensitivity"] }) {
  return (
    <section className="board">
      <header>
        <h2>The substitutions with other settings</h2>
        <span className="note">MDP</span>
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
        No data of the project gives the true values of these 2 settings. The gain of the MDP is an expected value inside the model. A chance of 0.333 means that the context has no memory.
      </p>
    </section>
  );
}

function Solvers({ e: { search, orders, goals } }: { e: Evaluation }) {
  return (
    <section className="board" tabIndex={0} aria-label="The algorithms against simple ways">
      <header>
        <h2>The algorithms against simple ways</h2>
        <span className="note">Genetic algorithm and MDP</span>
      </header>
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
              <div className="sub">Same minutes. {pct(orders.choice_share)} of the states have 2 or more lineups to choose from.</div>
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
      <p className="faint board-note">The MDP rows are expected values inside the model, not real results.</p>
    </section>
  );
}

function Ranges({ ranges }: { ranges: Evaluation["ranges"] }) {
  const seasons = [...new Set(ranges.map((r) => r.season))];
  const targets = [...new Set(ranges.map((r) => r.target))];
  return (
    <section className="board" tabIndex={0} aria-label="Real results inside the 80% range">
      <header>
        <h2>Real results inside the 80% range</h2>
        <span className="note">Ridge regression</span>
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
        <h2>Final wins inside the 90% range</h2>
        <span className="note">Season simulation, 30 teams</span>
      </header>
      <table className="table">
        <thead>
          <tr>
            <th>From</th>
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
                Game {Math.round(share * 82) + 1} <span className="faint">({off(share).toFixed(1)} wins off)</span>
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
        Independent games → with 1 strength shift for each team. The size of the shift was chosen on {season(Math.min(...seasons))}. We saw the later seasons in the same run, so they are a check and not a blind test.
      </p>
    </section>
  );
}
