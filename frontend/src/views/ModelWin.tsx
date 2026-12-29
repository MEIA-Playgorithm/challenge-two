import { useState } from "react";
import { activateWinModel, getWinModel, trainWinModel, type WinMetrics, type WinModelVersion } from "../api";
import { Await, Empty, Tabs } from "../components/ui";
import { useResource } from "../hooks/useResource";

export function ModelWin() {
  const model = useResource(getWinModel, []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function train() {
    setBusy(true); setError("");
    try { const next = await trainWinModel(); await activateWinModel(next.version); model.retry(); }
    catch (e) { setError(e instanceof Error ? e.message : "Training failed"); }
    finally { setBusy(false); }
  }
  return <><section className="answer"><div><h1>Who wins</h1><p className="sub">Six fixed candidates, selected on validation log loss. Test scores do not change the winner.</p></div><button className="btn" disabled={busy} onClick={train}>{busy ? "Training..." : "Train and activate"}</button></section>
    {error && <p role="alert">{error}</p>}<Await r={model} what="the classifier">{m => <WinBoards model={m} />}</Await></>;
}
function ScoreRow({ name, validation, test }: { name: string; validation: WinMetrics; test: WinMetrics }) {
  return <tr><td data-label="Candidate">{name}</td><td data-label="Validation loss">{validation.log_loss.toFixed(4)}</td><td data-label="Test loss">{test.log_loss.toFixed(4)}</td><td data-label="Accuracy">{(100 * test.accuracy).toFixed(2)}%</td><td data-label="Brier">{test.brier_score.toFixed(4)}</td><td data-label="ROC-AUC">{test.roc_auc.toFixed(4)}</td></tr>;
}
function ProbabilityChart({ points, label }: { points: [number, number][]; label: string }) {
  return <svg viewBox="0 0 360 250" width="100%" height="230" role="img" aria-label={label}><title>{label}</title>
    <path d="M40 20V210H340" fill="none" stroke="var(--dim)" /><path d="M40 210L340 20" fill="none" stroke="var(--dim)" strokeDasharray="4 4" />
    <path d={points.map(([x, y], i) => `${i ? "L" : "M"}${40 + 300 * x},${210 - 190 * y}`).join(" ")} fill="none" stroke="var(--mint)" strokeWidth="3" />
    <text x="40" y="230" fill="var(--dim)">0</text><text x="330" y="230" fill="var(--dim)">1</text><text x="22" y="25" fill="var(--dim)">1</text></svg>;
}
function WinBoards({ model }: { model: WinModelVersion }) {
  const [view, setView] = useState("comparison");
  const e = model.evidence[0]?.classification;
  if (!e) return <Empty title="No classifier evidence. Train a version." />;
  const importance = [...e.validation_importance].sort((a, b) => b.mean_log_loss_increase - a.mean_log_loss_increase).slice(0, 8);
  const maximum = Math.max(0.001, ...importance.map(i => Math.abs(i.mean_log_loss_increase)));
  return <><p className="sub">Selected {e.selected}. {model.features.length} inputs. Train {model.rows.train}, validation {model.rows.validation}, refit {model.rows.final}, test {model.rows.test}.</p>
    <Tabs id="win-evidence" label="Classifier evidence" value={view} onChange={setView} tabs={[["comparison", "Comparison"], ["calibration", "Calibration"], ["roc", "ROC"], ["importance", "Validation importance"]]} />
    <section className="board fill">{view === "comparison" && <table className="table fold"><thead><tr><th>Candidate</th><th>Validation loss</th><th>Test loss</th><th>Accuracy</th><th>Brier</th><th>ROC-AUC</th></tr></thead><tbody>
      {e.candidates.map(c => <ScoreRow key={c.name} name={c.name + (c.name === e.selected ? " (selected)" : "")} validation={c.validation} test={c.test} />)}
      {Object.entries(e.baselines.test).map(([name, test]) => { const validation = e.baselines.validation[name]; return validation ? <ScoreRow key={name} name={name} validation={validation} test={test} /> : null; })}
    </tbody></table>}
    {view === "calibration" && <><p className="sub">Predicted probability (x), observed home-win frequency (y). Ten bins. ECE {e.outcome.calibration.ece.toFixed(4)}.</p><ProbabilityChart label="Calibration" points={e.outcome.calibration.bins.map(b => [b.predicted, b.observed])} /></>}
    {view === "roc" && <><p className="sub">False-positive rate (x), true-positive rate (y). Threshold 0.5 for accuracy.</p><ProbabilityChart label="ROC curve" points={e.outcome.roc} /></>}
    {view === "importance" && <><p className="sub">Validation log-loss increase after permutation, five repeats, seed 42. Correlated inputs can share importance.</p><svg viewBox="0 0 700 300" width="100%" height="300" role="img" aria-label="Validation permutation importance"><title>Validation permutation importance</title>{importance.map((item, index) => <g key={item.feature}><text x="0" y={25 + 34 * index} fill="var(--dim)" fontSize="12">{item.feature}</text><rect x={item.mean_log_loss_increase < 0 ? 440 - 180 * Math.abs(item.mean_log_loss_increase) / maximum : 440} y={10 + 34 * index} width={180 * Math.abs(item.mean_log_loss_increase) / maximum} height="20" fill="var(--mint)" /><text x="630" y={25 + 34 * index} fill="var(--dim)" fontSize="12">{item.mean_log_loss_increase.toFixed(4)}</text></g>)}</svg></>}
    </section></>;
}
