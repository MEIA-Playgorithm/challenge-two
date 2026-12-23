import { useSearchParams } from "react-router-dom";
import { SEASON, getEvidence, getModels, getPlayerRoles, type Evidence, type ModelVersion } from "../api";
import { AvailabilityRule } from "../components/AvailabilityRule";
import { CompareBars, DiagonalPlot, Scatter } from "../components/charts";
import { ModelVersions } from "../components/ModelVersions";
import { Await, Empty, Src, Tabs, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { ALGORITHM_NAME, lastName, season } from "../lib/format";

const TABS = [
  { id: "game_result", label: "Game result" },
  { id: "availability", label: "Availability" },
  { id: "player_minutes", label: "Minutes" },
  { id: "player_performance", label: "Player stats" },
  { id: "roles", label: "Player roles" },
] as const;

const MAIN_METRIC: Record<string, { key: string; label: string; lower: boolean; digits: number }> = {
  game_result: { key: "mae_home_margin", label: "margin MAE", lower: true, digits: 2 },
  player_minutes: { key: "mae_minutes", label: "minutes MAE", lower: true, digits: 2 },
  player_performance: { key: "mae_points", label: "points MAE", lower: true, digits: 2 },
};

export function ModelsView() {
  const [params, setParams] = useSearchParams();
  const tab = TABS.find((t) => t.id === params.get("model"))?.id ?? "game_result";
  const name = tab === "player_minutes" ? "player_performance" : tab; // 1 model predicts the stats and the minutes
  const models = useResource(getModels, []);
  return (
    <div className="page">
      <Tabs id="models" label="Models" value={tab} onChange={(id) => setParams({ model: id })} tabs={TABS.map((t) => [t.id, t.label] as const)} />
      {tab === "roles" ? (
        <Roles />
      ) : tab === "availability" ? (
        <AvailabilityRule />
      ) : (
        <>
          <Await r={models} what="the models">
            {(ms) => {
              const m = ms.find((x) => x.name === name);
              return m ? <ModelPage key={tab} tab={tab} m={m} /> : <Empty title="No active version">Train a new version, then activate it.</Empty>;
            }}
          </Await>
          <ModelVersions key={tab} name={name} metric={MAIN_METRIC[tab]!} onActivated={models.retry} />
        </>
      )}
    </div>
  );
}

function ModelPage({ tab, m }: { tab: string; m: ModelVersion }) {
  const ev = useResource(() => getEvidence(tab), [tab]);
  const main = MAIN_METRIC[tab]!;
  const val = m.validation[main.key] ?? 0;
  const test = season(m.test_season);
  return (
    <>
      <Await r={ev} what="the evidence">
        {(e) => {
          const simple = e.baselines.filter((b) => !b.name.includes("tuned"));
          const bestSimple = simple.reduce((a, b) => ((b.metrics[main.key] ?? Infinity) < (a.metrics[main.key] ?? Infinity) ? b : a));
          const gain = (bestSimple.metrics[main.key] ?? 0) - (m.test[main.key] ?? 0);
          return (
            <>
              <section className="answer">
                <div>
                  <h1>
                    On the {test} test, {ALGORITHM_NAME[m.algorithm]} beats the best simple baseline ({bestSimple.name}) by{" "}
                    <Src k="metrics">
                      <b>{gain.toFixed(main.digits)}</b>
                    </Src>{" "}
                    {main.label}.
                  </h1>
                  <p className="sub">
                    Target {m.targets.join(", ")}. Trained on {season(m.first_season)} to {season(m.validation_season - 1)} ({m.rows.train.toLocaleString("en")} rows), tuned on {season(m.validation_season)} (
                    {m.rows.validation.toLocaleString("en")} rows, {main.label} {val.toFixed(main.digits)}), tested on {test} ({m.rows.test.toLocaleString("en")} rows){" "}
                    <span className="badge warn">
                      <Term k="inspected">inspected</Term>
                    </span>{" "}
                    <Src k="metrics">
                      <span className="badge warn">Illustrative numbers</span>
                    </Src>
                  </p>
                </div>
              </section>
              <Evidence e={e} m={m} main={main} />
            </>
          );
        }}
      </Await>
    </>
  );
}

function Evidence({ e, m, main }: { e: Evidence; m: ModelVersion; main: { key: string; label: string; lower: boolean; digits: number } }) {
  const fmt = (v: number) => v.toFixed(main.digits);
  return (
    <div className="models-grid fill">
      <section className="board">
        <header>
          <h2>
            Against <Term k="baseline">baselines</Term>
          </h2>
          <span className="note">{season(m.test_season)}, same games</span>
        </header>
        <CompareBars
          lowerIsBetter={main.lower}
          rows={[{ name: ALGORITHM_NAME[m.algorithm], value: m.test[main.key] ?? 0, tag: "deployed" }, ...e.baselines.map((b) => ({ name: b.name, value: b.metrics[main.key] ?? 0 }))]}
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
            {e.baselines.map((b) => (
              <tr key={b.name}>
                <td>{b.name}</td>
                <td className="r num">{b.gap_interval ? `${b.gap_interval[0].toFixed(3)} to ${b.gap_interval[1].toFixed(3)}${b.gap_interval[0] <= 0 && b.gap_interval[1] >= 0 ? " (includes 0)" : ""}` : "n/a"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="faint" style={{ fontSize: 13, marginTop: 6 }}>
          Negative gap: the deployed model is better. Block bootstrap over game days. A tree model replaces the linear one only when it wins on both folds by 2% MAE.
        </p>
      </section>

      <section className="board">
        {e.calibration ? (
          <>
            <header>
              <h2>
                <Term k="calibration">Calibration</Term>
              </h2>
              <span className="note">
                <Term k="ece">ECE</Term> <Src k="metrics">{e.calibration.ece.toFixed(3)}</Src>
              </span>
            </header>
            <DiagonalPlot
              points={e.calibration.bins.map((b) => ({ x: b.predicted, y: b.observed, n: b.n }))}
              label={`Calibration, expected calibration error ${e.calibration.ece}`}
              xLabel="said"
              yLabel="happened"
            />
          </>
        ) : e.residuals ? (
          <>
            <header>
              <h2>Residuals</h2>
              <span className="note">real minus predicted, 160 sampled rows</span>
            </header>
            <ResidualPlot points={e.residuals} />
          </>
        ) : null}
        {e.curves && (
          <div className="strip" style={{ marginTop: 12, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, alignItems: "center" }}>
            <div>
              <h3 style={{ fontSize: 14, fontWeight: 500 }} className="dim">
                <Term k="roc">ROC curve</Term>
              </h3>
              <DiagonalPlot points={e.curves.roc.map(([x, y]) => ({ x, y }))} label="ROC curve" xLabel="false alarms" yLabel="hits" dots={false} />
            </div>
            <div>
              <h3 style={{ fontSize: 14, fontWeight: 500 }} className="dim">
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
                  {e.curves.confusion.map((row, i) => (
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
            </div>
          </div>
        )}
      </section>

      <section className="board">
        <header>
          <h2>
            <Term k="leakage">Leakage</Term> tests
          </h2>
          <span className="note">
            {e.leakage.filter((l) => l.passed).length} of {e.leakage.length} pass{" "}
            <Src k="metrics">
              <span className="badge warn">Illustrative, no test ran</span>
            </Src>
          </span>
        </header>
        <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 8, fontSize: 14 }}>
          {e.leakage.map((l) => (
            <li key={l.test} style={{ display: "grid", gridTemplateColumns: "auto 1fr", gap: 8 }}>
              <span className={`badge ${l.passed ? "ok" : "bad"}`}>{l.passed ? "Pass" : "Fail"}</span>
              <span>
                {l.test}
                <div className="sub dim" style={{ fontSize: 12.5 }}>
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
          <h2>Tuning, 2 folds</h2>
          <span className="note">Selected by the mean, then frozen</span>
        </header>
        <div className="scroll" tabIndex={0} role="region" aria-label="Tuning results">
          <table className="table">
            <thead>
              <tr>
                <th>Parameters</th>
                <th className="r">Fold {season(m.validation_season - 1)}</th>
                <th className="r">Fold {season(m.validation_season)}</th>
                <th className="r">
                  <Src k="metrics">Mean</Src>
                </th>
              </tr>
            </thead>
            <tbody>
              {e.tuning.map((t) => {
                const best = Math.min(...e.tuning.map((x) => x.mean)) === t.mean;
                return (
                  <tr key={JSON.stringify(t.parameters)}>
                    <td className="num">
                      {Object.entries(t.parameters)
                        .map(([k, v]) => `${k} ${v}`)
                        .join(", ")}
                    </td>
                    <td className="r num">{t.fold_a.toFixed(4)}</td>
                    <td className="r num">{t.fold_b.toFixed(4)}</td>
                    <td className="r num" style={{ fontWeight: best ? 700 : 400 }}>
                      {t.mean.toFixed(4)} {best && <span className="mint">chosen</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="board">
        {e.forward ? (
          <>
            <header>
              <h2>
                <Term k="forward">Forward holdout</Term>
              </h2>
              <span className="note">
                {e.forward.games} games of {season(m.test_season + 1)}, scored once
              </span>
            </header>
            <div className="stats">
              <div className="stat">
                <small>Margin MAE, points</small>
                <strong>
                  <Src k="metrics">{e.forward.metrics.mae_home_margin?.toFixed(2)}</Src>
                </strong>
              </div>
              <div className="stat">
                <small>Winner right</small>
                <strong>
                  <Src k="metrics">{((e.forward.metrics.accuracy ?? 0) * 100).toFixed(1)}%</Src>
                </strong>
              </div>
            </div>
            <p className="dim" style={{ fontSize: 14, marginTop: 10 }}>
              Gap to Elo: {e.forward.metrics.mae_gap_to_elo_low?.toFixed(2)} to {e.forward.metrics.mae_gap_to_elo_high?.toFixed(2)} points. The interval includes zero, so
              this clean test cannot say the model beats Elo.
            </p>
          </>
        ) : (
          <>
            <header>
              <h2>
                <Src k="metrics" extra="Coefficients of the stored model, on standardised inputs.">Largest coefficients</Src>
              </h2>
            </header>
            <table className="table">
              <tbody>
                {(e.coefficients ?? []).map((c) => (
                  <tr key={c.feature}>
                    <td className="num">{c.feature}</td>
                    <td className="r num">{c.value.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="faint" style={{ fontSize: 13, marginTop: 8 }}>
              No forward holdout for this model yet.
            </p>
          </>
        )}
      </section>
    </div>
  );
}

function ResidualPlot({ points }: { points: { predicted: number; residual: number }[] }) {
  const W = 300;
  const H = 220;
  const p = 28;
  const maxX = Math.max(...points.map((d) => d.predicted));
  const maxR = Math.max(...points.map((d) => Math.abs(d.residual)));
  const X = (v: number) => p + (v / maxX) * (W - p - 8);
  const Y = (v: number) => H / 2 - (v / maxR) * (H / 2 - 12);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Residuals against predicted value, centred on zero">
      <line x1={p} x2={W - 8} y1={H / 2} y2={H / 2} stroke="var(--line-strong)" />
      {points.map((d, i) => (
        <circle key={i} cx={X(d.predicted)} cy={Y(d.residual)} r={2.6} fill="var(--mint)" fillOpacity="0.55" />
      ))}
      <text x={W / 2} y={H - 4} textAnchor="middle" fontSize="11" fill="var(--dim)">
        predicted
      </text>
    </svg>
  );
}

const ROLE_COLORS: Record<string, string> = {
  Creator: "var(--mint)",
  "Scoring wing": "var(--ball)",
  Connector: "var(--dim)",
  "Interior big": "var(--amber)",
};

function Roles() {
  const r = useResource(() => getPlayerRoles(SEASON), []);
  return (
    <Await r={r} what="player roles" isEmpty={(d) => d.players.length === 0}>
      {(d) => (
        <>
          <section className="answer">
            <div>
              <h1>
                {d.roles.length} player roles, from per 36 minute rates.
              </h1>
              <p className="sub">Boston players are named, Miami players are unnamed points (hover for the name). Shape and colour both mark the role.</p>
            </div>
          </section>
          <div className="roles-grid fill">
            <section className="board">
              <Scatter
                points={d.players.map((p) => ({ x: p.x, y: p.y, label: p.name, short: p.name.includes("(MIA)") ? "" : lastName(p.name), group: p.role }))}
                label="Player roles on two axes"
                xLabel="more scoring and passing"
                yLabel="more rebounding, less passing"
                colors={ROLE_COLORS}
              />
            </section>
            <section className="board">
              <header>
                <h2>Role centres</h2>
                <span className="note">per 36 minutes</span>
              </header>
              <table className="table">
                <thead>
                  <tr>
                    <th>Role</th>
                    <th className="r">Pts</th>
                    <th className="r">Reb</th>
                    <th className="r">Ast</th>
                  </tr>
                </thead>
                <tbody>
                  {d.roles.map((role, i) => (
                    <tr key={role.role}>
                      <td>
                        <span aria-hidden="true" style={{ color: ROLE_COLORS[role.role] }}>
                          {["●", "■", "▲", "◆"][i]}
                        </span>{" "}
                        {role.role}
                      </td>
                      <td className="r num">{role.centre.points_per_36?.toFixed(1)}</td>
                      <td className="r num">{role.centre.rebounds_per_36?.toFixed(1)}</td>
                      <td className="r num">{role.centre.assists_per_36?.toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="faint" style={{ fontSize: 13, marginTop: 10 }}>
                Mock: simple rules on two fixed axes. The real R1 fits K-means and PCA on the training seasons and picks the count by silhouette score.
              </p>
            </section>
          </div>
        </>
      )}
    </Await>
  );
}
