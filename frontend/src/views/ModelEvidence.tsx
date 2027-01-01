import type { Evidence, ModelVersion } from "../api";
import { CompareBars, DiagonalPlot, LearningCurve } from "../components/charts";
import { Src, Term } from "../components/ui";
import { ALGORITHM_NAME, pct, season, signed } from "../lib/format";
import { baselineName, featureName, TARGET_NAME } from "../lib/models";
import type { MainMetric } from "./Models";

// What each passed leakage test means in plain words. The exact result stays below it.
const LEAKAGE: Record<string, string> = {
  "Season order": "It is never scored on a season that it learned from.",
  "Shuffled target": "With shuffled results it learns nothing, as it should.",
  "Earlier games only": "Its inputs use only the games before that day.",
};

// The evidence boards of one target of the active version, in 2 views. Page: Models (Results and Checks).
export function ModelEvidence({ e, m, main, view }: { e: Evidence; m: ModelVersion; main: MainMetric; view: "results" | "checks" }) {
  const fmt = (v: number) => v.toFixed(main.digits);
  const unit = main.target === "home_margin" ? "games" : "player games";
  const error = m.test[main.key] ?? 0;
  const best = e.baselines.reduce((a, b) => (b.mae < a.mae ? b : a));
  return view === "results" ? (
    <div className="models-results fill">
      <section className="board">
        <header>
          <h2>
            Against <Term k="baseline">simple rules</Term>
          </h2>
          <span className="note">
            Average error in {main.unit}, {season(m.test_season)}. Lower is better.
          </span>
        </header>
        <CompareBars lowerIsBetter fromZero rows={[{ name: "The app", value: error }, ...e.baselines.map((b) => ({ name: baselineName(b.name), value: b.mae }))]} format={fmt} />
        <table className="table" style={{ marginTop: 14 }}>
          <thead>
            <tr>
              <th>The app minus</th>
              <th className="r">
                <Src k="metrics">95% interval</Src>
              </th>
            </tr>
          </thead>
          <tbody>
            {e.baselines.map(({ name, gap_interval: [low, high] }) => (
              <tr key={name}>
                <td>{baselineName(name)}</td>
                <td className="r num">
                  {low.toFixed(3)} to {high.toFixed(3)}
                  {low <= 0 && high >= 0 ? " (includes 0)" : ""}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="faint board-note">
          An interval all below 0: the app is better, and it is not luck. Exact result: {ALGORITHM_NAME[m.algorithm]}, <Term k="mae">MAE</Term> {fmt(error)} against {fmt(best.mae)}, a gap of {signed(error - best.mae, main.digits)}. The interval is
          a block bootstrap over game days.
        </p>
        <p className="faint board-note">
          Trained on {season(m.first_season)} to {season(m.validation_season - 1)} ({m.rows.train.toLocaleString("en")} {unit}). Choices made on {season(m.validation_season)} ({m.rows.validation.toLocaleString("en")}, MAE{" "}
          {fmt(m.validation[main.key] ?? 0)}). Tested on {season(m.test_season)} ({m.rows.test.toLocaleString("en")}).
        </p>
      </section>

      {e.forward && (
        <section className="board">
          <Forward forward={e.forward} unit={unit} main={main} />
          {main.target === "points" && <OtherStats m={m} />}
        </section>
      )}

      {e.outcome ? (
        <Outcome outcome={e.outcome} />
      ) : (
        <section className="board">
          <Residuals points={e.residuals} />
        </section>
      )}
    </div>
  ) : (
    <div className="models-checks fill">
      <section className="board">
        <header>
          <h2>
            Does it <Term k="leakage">look into the future</Term>?
          </h2>
          <span className="note">
            {e.leakage.filter((l) => l.passed).length} of {e.leakage.length} leakage tests pass
          </span>
        </header>
        <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 4, fontSize: 14, lineHeight: 1.3 }}>
          {e.leakage.map((l) => (
            <li key={l.test} style={{ display: "grid", gridTemplateColumns: "auto 1fr", gap: 8 }}>
              <span className={`badge ${l.passed ? "ok" : "bad"}`}>{l.passed ? "Pass" : "Fail"}</span>
              <span>
                {(l.passed && LEAKAGE[l.test]) || l.test}
                <div className="sub dim" style={{ fontSize: 12.5, lineHeight: 1.25 }}>
                  {l.test}. {l.detail}
                </div>
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section className="board">
        <header>
          <h2>
            <Term k="ablation">Which information helps?</Term>
          </h2>
        </header>
        <Ablation rows={e.ablation} fmt={fmt} note={`Ablation: ${main.label} in ${main.unit} on ${season(m.validation_season)} (validation)`} />
      </section>

      <section className="board">
        <header>
          <h2>Which method?</h2>
          <span className="note">2 folds, each trained on earlier seasons</span>
        </header>
        <table className="table">
          <thead>
            <tr>
              <th>Method</th>
              <th className="r">{season(m.validation_season - 1)}</th>
              <th className="r">{season(m.validation_season)}</th>
              <th className="r">
                <Src k="metrics">Mean</Src>
              </th>
            </tr>
          </thead>
          <tbody>
            {e.algorithms.map((a) => (
              <tr key={a.algorithm}>
                <td>
                  {ALGORITHM_NAME[a.algorithm]} {a.algorithm === m.algorithm && <span className="mint">used</span>}
                </td>
                <td className="r num">{a.fold_a.toFixed(2)}</td>
                <td className="r num">{a.fold_b.toFixed(2)}</td>
                <td className="r num">{a.mean.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {e.algorithms.length > 1 && new Set(e.algorithms.map((a) => a.mean.toFixed(2))).size === 1 && <p className="faint board-note">The methods are equal to 2 decimals, so the choice hardly matters.</p>}
      </section>

      <section className="board">
        <header>
          <h2>
            <Src k="metrics" extra="Each coefficient times the spread (standard deviation) of its feature.">
              What moves it most
            </Src>
          </h2>
          <span className="note">
            Largest coefficients, in {main.unit}
            {main.target === "home_margin" ? ". Above 0 helps the home team" : ""}
          </span>
        </header>
        <table className="table">
          <tbody>
            {e.coefficients.map((c) => (
              <tr key={c.feature}>
                <td title={c.feature}>{featureName(c.feature)}</td>
                <td className="r num">{signed(c.value, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {e.learning_curve && e.learning_curve.length > 1 && (
        <section className="board">
          <header>
            <h2>
              <Term k="learningCurve">Would more data help?</Term>
            </h2>
            <span className="note">Learning curve, {main.label}</span>
          </header>
          <LearningCurve points={e.learning_curve} format={fmt} />
        </section>
      )}
    </div>
  );
}

// The saved model on the season after the test season, against the best simple baseline.
function Forward({ forward, unit, main }: { forward: NonNullable<Evidence["forward"]>; unit: string; main: MainMetric }) {
  const best = forward.baselines.reduce((a, b) => (b.mae < a.mae ? b : a));
  const [low, high] = best.gap_interval;
  return (
    <>
      <header>
        <h2>
          <Term k="forward">The season after</Term>
        </h2>
        <span className="note">
          {forward.rows.toLocaleString("en")} {unit} of {season(forward.season)}, never used to train or to choose (forward holdout)
        </span>
      </header>
      <div className="stats">
        <div className="stat">
          <small>Average error, {main.unit}</small>
          <strong>
            <Src k="metrics">{forward.mae.toFixed(main.digits)}</Src>
          </strong>
        </div>
        {forward.winner_right !== null && (
          <div className="stat">
            <small>Right winner</small>
            <strong>
              <Src k="metrics">{pct(forward.winner_right, 1)}</Src>
            </strong>
          </div>
        )}
      </div>
      <p className="dim" style={{ fontSize: 14, marginTop: 10 }}>
        {low <= 0 && high >= 0 ? "Too few games to say if it beats the best simple rule." : high < 0 ? "It beats the best simple rule here." : "The best simple rule does better here."}
      </p>
      <p className="faint board-note">
        {baselineName(best.name)}: {best.mae.toFixed(main.digits)}. Gap {signed(forward.mae - best.mae, 2)}, 95% interval {low.toFixed(3)} to {high.toFixed(3)}
        {low <= 0 && high >= 0 ? ", which includes 0" : ""}.
      </p>
    </>
  );
}

// The points have their own boards. The same test for the rebounds and the assists.
function OtherStats({ m }: { m: ModelVersion }) {
  const others = m.evidence.filter((x) => x.target === "rebounds_total" || x.target === "assists");
  if (!others.length) return null;
  return (
    <>
      <h3 className="trust-sub">Rebounds and assists, {season(m.test_season)}</h3>
      <table className="table">
        <thead>
          <tr>
            <th>Average error</th>
            <th className="r">
              <Src k="metrics">The app</Src>
            </th>
            <th className="r">Best simple rule</th>
          </tr>
        </thead>
        <tbody>
          {others.map((x) => (
            <tr key={x.target}>
              <td>{TARGET_NAME[x.target] ?? x.target}</td>
              <td className="r num">{m.test[`mae_${x.target}`]?.toFixed(2) ?? "n/a"}</td>
              <td className="r num">{Math.min(...x.baselines.map((b) => b.mae)).toFixed(2)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

// Calibration, ROC curve and confusion of the win chances. Only the home margin has them.
function Outcome({ outcome: { calibration, roc, confusion } }: { outcome: NonNullable<Evidence["outcome"]> }) {
  return (
    <>
      <section className="board">
      <header>
        <h2>
          <Term k="calibration">Is a 70% really 70%?</Term>
        </h2>
        <span className="note">
          Calibration: {pct(calibration.ece, 1)} apart on average (<Term k="ece">ECE</Term> <Src k="metrics">{calibration.ece.toFixed(3)}</Src>)
        </span>
      </header>
      <DiagonalPlot
        points={calibration.bins.map((b) => ({ x: b.predicted, y: b.observed, n: b.n }))}
        label={`Calibration, expected calibration error ${calibration.ece.toFixed(3)}`}
        xLabel="win chance it said"
        yLabel="how often it happened"
      />
      <p className="faint board-note">A dot on the line is a perfect chance. A larger dot has more games.</p>
      </section>

      <section className="board">
        <header>
          <h2>
            <Term k="roc">Does it tell winners from losers?</Term>
          </h2>
          <span className="note">ROC curve: the further above the dashed line, the better</span>
        </header>
        <DiagonalPlot points={roc.map(([x, y]) => ({ x, y }))} label="ROC curve" xLabel="false alarms" yLabel="hits" dots={false} />
        <h3 style={{ fontSize: 14, fontWeight: 500, marginTop: 8 }} className="dim">
          Games of the test (confusion matrix)
        </h3>
        <table className="table num" style={{ fontSize: 13 }}>
          <thead>
            <tr>
              <th />
              <th className="r">
                <Src k="metrics">Said away win</Src>
              </th>
              <th className="r">Said home win</th>
            </tr>
          </thead>
          <tbody>
            {confusion.map((row, i) => (
              <tr key={i}>
                <td className="dim">{i ? "Home team won" : "Away team won"}</td>
                {row.map((v, j) => (
                  <td key={j} className="r" style={{ fontWeight: i === j ? 700 : 400 }}>
                    {v.toLocaleString("en")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}

function Residuals({ points }: { points: Evidence["residuals"] }) {
  const W = 300;
  const H = 220;
  const p = 28;
  const maxX = Math.max(...points.map((d) => d.predicted));
  const maxR = Math.max(...points.map((d) => Math.abs(d.residual)));
  const X = (v: number) => p + (v / maxX) * (W - p - 8);
  const Y = (v: number) => H / 2 - (v / maxR) * (H / 2 - 12);
  return (
    <>
      <header>
        <h2>Where does it miss?</h2>
        <span className="note">Residuals: real minus predicted, {points.length} random games. Above the line, the player did more.</span>
      </header>
      <div className="plot">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Residuals against predicted value, centred on zero">
        <line x1={p} x2={W - 8} y1={H / 2} y2={H / 2} stroke="var(--line-strong)" />
        {points.map((d, i) => (
          <circle key={i} cx={X(d.predicted)} cy={Y(d.residual)} r={2.6} fill="var(--mint)" fillOpacity="0.55" />
        ))}
        <text x={W / 2} y={H - 4} textAnchor="middle" fontSize="11" fill="var(--dim)">
          predicted
        </text>
      </svg>
      </div>
    </>
  );
}

// The groups of inputs, by how much worse the model gets without each one.
function Ablation({ rows, fmt, note }: { rows: Evidence["ablation"]; fmt: (v: number) => string; note: string }) {
  const all = rows.find((r) => r.group === "All features");
  if (!all) return null;
  const groups = rows
    .filter((r) => r !== all)
    .map((r) => ({ name: r.group.replace(/^Without /, ""), score: r.score, change: r.score - all.score }))
    .sort((a, b) => b.change - a.change);
  const top = groups[0];
  return (
    <>
      {top && top.change > 0 && (
        <p className="trust-lead">
          Most of all: {top.name}. Without it, the error goes from {fmt(all.score)} to {fmt(top.score)}.
        </p>
      )}
      <table className="table">
        <thead>
          <tr>
            <th>Without</th>
            <th className="r">Error</th>
            <th className="r">Change</th>
          </tr>
        </thead>
        <tbody>
          {groups.map((g) => (
            <tr key={g.name}>
              <td>{g.name.charAt(0).toUpperCase() + g.name.slice(1)}</td>
              <td className="r num">{fmt(g.score)}</td>
              <td className="r num">{signed(g.change, 3)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="faint board-note">{note}. With everything: {fmt(all.score)}. A change close to 0: the other inputs already say the same.</p>
    </>
  );
}
