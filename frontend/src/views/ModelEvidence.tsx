import type { Evidence, ModelVersion } from "../api";
import { CompareBars, DiagonalPlot, LearningCurve } from "../components/charts";
import { Src, Term } from "../components/ui";
import { ALGORITHM_NAME, pct, season, signed } from "../lib/format";

// The evidence boards of one target of the active version, in 2 views. Page: Models (Results and Checks).
export function ModelEvidence({ e, m, main, view }: { e: Evidence; m: ModelVersion; main: { key: string; label: string; digits: number }; view: "results" | "checks" }) {
  const fmt = (v: number) => v.toFixed(main.digits);
  return view === "results" ? (
    <div className="models-results fill">
      <section className="board">
        <header>
          <h2>
            Against <Term k="baseline">baselines</Term>
          </h2>
          <span className="note">{season(m.test_season)}, same games</span>
        </header>
        <CompareBars
          lowerIsBetter
          rows={[{ name: ALGORITHM_NAME[m.algorithm], value: m.test[main.key] ?? 0, tag: "deployed" }, ...e.baselines.map((b) => ({ name: b.name, value: b.mae }))]}
          format={fmt}
        />
        <table className="table" style={{ marginTop: 14 }}>
          <thead>
            <tr>
              <th>Baseline</th>
              <th className="r">
                <Src k="metrics">Gap, 95% interval</Src>
              </th>
            </tr>
          </thead>
          <tbody>
            {e.baselines.map(({ name, gap_interval: [low, high] }) => (
              <tr key={name}>
                <td>{name}</td>
                <td className="r num">
                  {low.toFixed(3)} to {high.toFixed(3)}
                  {low <= 0 && high >= 0 ? " (includes 0)" : ""}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="faint" style={{ fontSize: 13, marginTop: 6 }}>
          Negative gap: the deployed model is better. Block bootstrap over game days.
        </p>
      </section>

      {e.forward && (
        <section className="board">
          <Forward forward={e.forward} unit={e.outcome ? "games" : "player lines"} main={main} />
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
            <Term k="leakage">Leakage</Term> tests
          </h2>
          <span className="note">
            {e.leakage.filter((l) => l.passed).length} of {e.leakage.length} pass
          </span>
        </header>
        <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 4, fontSize: 14, lineHeight: 1.3 }}>
          {e.leakage.map((l) => (
            <li key={l.test} style={{ display: "grid", gridTemplateColumns: "auto 1fr", gap: 8 }}>
              <span className={`badge ${l.passed ? "ok" : "bad"}`}>{l.passed ? "Pass" : "Fail"}</span>
              <span>
                {l.test}
                <div className="sub dim" style={{ fontSize: 12.5, lineHeight: 1.25 }}>
                  {l.detail}
                </div>
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section className="board">
        <header>
          <h2>
            <Term k="ablation">Ablation</Term>
          </h2>
          <span className="note">
            {season(m.validation_season)} validation {main.label}
          </span>
        </header>
        <CompareBars lowerIsBetter rows={e.ablation.map((a) => ({ name: a.group, value: a.score }))} format={fmt} />
      </section>

      <section className="board">
        <header>
          <h2>Linear or ridge</h2>
          <span className="note">2 folds, trained on earlier seasons</span>
        </header>
        <table className="table">
          <thead>
            <tr>
              <th>Algorithm</th>
              <th className="r">Fold {season(m.validation_season - 1)}</th>
              <th className="r">Fold {season(m.validation_season)}</th>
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
                <td className="r num">{a.fold_a.toFixed(4)}</td>
                <td className="r num">{a.fold_b.toFixed(4)}</td>
                <td className="r num">{a.mean.toFixed(4)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="board">
        <header>
          <h2>
            <Src k="metrics" extra="Each coefficient times the spread (standard deviation) of its feature.">
              Largest coefficients
            </Src>
          </h2>
        </header>
        <table className="table">
          <tbody>
            {e.coefficients.map((c) => (
              <tr key={c.feature}>
                <td className="num">{c.feature}</td>
                <td className="r num">{c.value.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {e.learning_curve && e.learning_curve.length > 1 && (
        <section className="board">
          <header>
            <h2>
              <Term k="learningCurve">Learning curve</Term>
            </h2>
            <span className="note">{main.label}, lower is better</span>
          </header>
          <LearningCurve points={e.learning_curve} format={fmt} />
        </section>
      )}
    </div>
  );
}

// The saved model on the season after the test season, against the best simple baseline.
function Forward({ forward, unit, main }: { forward: NonNullable<Evidence["forward"]>; unit: string; main: { label: string; digits: number } }) {
  const best = forward.baselines.reduce((a, b) => (b.mae < a.mae ? b : a));
  const [low, high] = best.gap_interval;
  return (
    <>
      <header>
        <h2>
          <Term k="forward">Forward holdout</Term>
        </h2>
        <span className="note">
          {forward.rows.toLocaleString("en")} {unit} of {season(forward.season)}, never used to train or choose
        </span>
      </header>
      <div className="stats">
        <div className="stat">
          <small style={{ textTransform: "capitalize" }}>{main.label}</small>
          <strong>
            <Src k="metrics">{forward.mae.toFixed(main.digits)}</Src>
          </strong>
        </div>
        {forward.winner_right !== null && (
          <div className="stat">
            <small>Winner right</small>
            <strong>
              <Src k="metrics">{pct(forward.winner_right, 1)}</Src>
            </strong>
          </div>
        )}
      </div>
      <p className="dim" style={{ fontSize: 14, marginTop: 10 }}>
        Gap to the best simple baseline ({best.name}): {signed(forward.mae - best.mae, 2)}, 95% interval {low.toFixed(3)} to {high.toFixed(3)}, which{" "}
        {low <= 0 && high >= 0 ? "includes zero, so this test cannot say which is better" : high < 0 ? "does not include zero: the model is better" : "does not include zero: the baseline is better"}.
      </p>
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
          <Term k="calibration">Calibration</Term>
        </h2>
        <span className="note">
          <Term k="ece">ECE</Term> <Src k="metrics">{calibration.ece.toFixed(3)}</Src>
        </span>
      </header>
      <DiagonalPlot
        points={calibration.bins.map((b) => ({ x: b.predicted, y: b.observed, n: b.n }))}
        label={`Calibration, expected calibration error ${calibration.ece.toFixed(3)}`}
        xLabel="said"
        yLabel="happened"
      />
      </section>

      <section className="board">
        <header>
          <h2>
            <Term k="roc">ROC curve</Term>
          </h2>
        </header>
        <DiagonalPlot points={roc.map(([x, y]) => ({ x, y }))} label="ROC curve" xLabel="false alarms" yLabel="hits" dots={false} />
        <h3 style={{ fontSize: 14, fontWeight: 500, marginTop: 8 }} className="dim">
          Confusion, test
        </h3>
        <table className="table num" style={{ fontSize: 13 }}>
          <thead>
            <tr>
              <th />
              <th className="r">
                <Src k="metrics">Said no</Src>
              </th>
              <th className="r">Said yes</th>
            </tr>
          </thead>
          <tbody>
            {confusion.map((row, i) => (
              <tr key={i}>
                <td className="dim">{i ? "Was yes" : "Was no"}</td>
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
        <h2>Residuals</h2>
        <span className="note">real minus predicted, {points.length} sampled rows</span>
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
