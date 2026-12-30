import { useState } from "react";
import { activateWinModel, getWinModel, trainWinModel, type WinMetrics, type WinModelVersion } from "../api";
import { CompareBars, DiagonalPlot } from "../components/charts";
import { Await, Empty, Src, Tabs } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { pct, season } from "../lib/format";
import { candidateName, featureName, splitText } from "../lib/models";

// The classifiers of the winner against 2 simple rules. Page: Models (Who wins).
export function ModelWin() {
  const model = useResource(getWinModel, []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function train() {
    setBusy(true);
    setError("");
    try {
      const next = await trainWinModel();
      await activateWinModel(next.version);
      model.retry();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Training failed");
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <section className="answer">
        <div>
          <WinAnswer model={model.data} />
        </div>
        <div className="aside">
          <button className="btn" disabled={busy} onClick={train}>
            {busy ? "Training..." : "Train and activate"}
          </button>
        </div>
      </section>
      {error && <p role="alert">{error}</p>}
      <Await r={model} what="the classifiers">
        {(m) => <WinBoards model={m} />}
      </Await>
    </>
  );
}

function WinAnswer({ model }: { model: WinModelVersion | null }) {
  const e = model?.evidence[0]?.classification;
  const chosen = e?.candidates.find((c) => c.name === e.selected);
  const elo = e?.baselines.test.elo;
  if (!model || !e || !chosen || !elo) return <h1>Who wins</h1>;
  return (
    <>
      <h1>
        {candidateName(e.selected)} names the right winner in{" "}
        <Src k="metrics">
          <b>{pct(chosen.test.accuracy, 1)}</b>
        </Src>{" "}
        of the {season(model.test_season)} games. Elo alone: {pct(elo.accuracy, 1)}.
      </h1>
      <p className="sub">
        {model.features.length} inputs. {splitText(model)} The lowest log loss on the validation season wins, so the test scores never choose.
      </p>
    </>
  );
}

function ScoreRow({ name, validation, test, selected = false }: { name: string; validation: WinMetrics; test: WinMetrics; selected?: boolean }) {
  return (
    <tr>
      <td>
        {candidateName(name)} {selected && <span className="mint">chosen</span>}
      </td>
      <td className="r num" data-label="Validation log loss">{validation.log_loss.toFixed(4)}</td>
      <td className="r num" data-label="Test log loss">{test.log_loss.toFixed(4)}</td>
      <td className="r num" data-label="Right winner">{pct(test.accuracy, 1)}</td>
      <td className="r num" data-label="Brier score">{test.brier_score.toFixed(4)}</td>
      <td className="r num" data-label="ROC AUC">{test.roc_auc.toFixed(3)}</td>
    </tr>
  );
}

function WinBoards({ model }: { model: WinModelVersion }) {
  const [view, setView] = useState("comparison");
  const e = model.evidence[0]?.classification;
  if (!e) return <Empty title="No classifier evidence. Train a version." />;
  const importance = [...e.validation_importance].sort((a, b) => b.mean_log_loss_increase - a.mean_log_loss_increase).slice(0, 8);
  const bestTest = e.candidates.reduce((a, b) => (b.test.log_loss < a.test.log_loss ? b : a));
  return (
    <>
      <Tabs
        id="win-evidence"
        label="Classifier evidence"
        value={view}
        onChange={setView}
        tabs={[
          ["comparison", "Comparison"],
          ["curves", "Calibration and ROC"],
          ["importance", "What matters"],
        ]}
      />
      {view === "comparison" && (
        <section className="board fill">
          <table className="table fold">
            <thead>
              <tr>
                <th>Model or rule</th>
                <th className="r">Validation log loss</th>
                <th className="r">Test log loss</th>
                <th className="r">Right winner</th>
                <th className="r">Brier score</th>
                <th className="r">ROC AUC</th>
              </tr>
            </thead>
            <tbody>
              {e.candidates.map((c) => (
                <ScoreRow key={c.name} name={c.name} validation={c.validation} test={c.test} selected={c.name === e.selected} />
              ))}
              {Object.entries(e.baselines.test).map(([name, test]) => {
                const validation = e.baselines.validation[name];
                return validation ? <ScoreRow key={name} name={name} validation={validation} test={test} /> : null;
              })}
            </tbody>
          </table>
          <p className="faint board-note">
            Log loss and Brier score: lower is better, and they punish a wrong chance that was said with confidence.
            {bestTest.name !== e.selected && ` ${candidateName(bestTest.name)} has the lowest loss on the test season. We chose before we saw it, so we do not switch.`}
          </p>
        </section>
      )}
      {view === "curves" && (
        <div className="settings-grid fill">
          <section className="board">
            <header>
              <h2>Calibration</h2>
              <span className="note">Test, error {e.outcome.calibration.ece.toFixed(3)}</span>
            </header>
            <DiagonalPlot points={e.outcome.calibration.bins.map((b) => ({ x: b.predicted, y: b.observed, n: b.n }))} label="Calibration of the classifier" xLabel="said" yLabel="happened" />
          </section>
          <section className="board">
            <header>
              <h2>ROC curve</h2>
              <span className="note">Test</span>
            </header>
            <DiagonalPlot points={e.outcome.roc.map(([x, y]) => ({ x, y }))} label="ROC curve of the classifier" xLabel="false alarms" yLabel="hits" dots={false} />
          </section>
        </div>
      )}
      {view === "importance" && (
        <section className="board fill">
          <header>
            <h2>What the model loses without each input</h2>
            <span className="note">Rise of the validation log loss when the input is shuffled</span>
          </header>
          <CompareBars rows={importance.map((i) => ({ name: featureName(i.feature), value: i.mean_log_loss_increase }))} format={(v) => v.toFixed(4)} />
          <p className="faint board-note">Mean of 5 shuffles. Inputs that say nearly the same share their importance, for example the shooting of the last 5 and of the last 10 games.</p>
        </section>
      )}
    </>
  );
}
