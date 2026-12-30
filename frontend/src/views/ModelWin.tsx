import { useState } from "react";
import { activateWinModel, getWinModel, trainWinModel, type WinMetrics, type WinModelVersion } from "../api";
import { CompareBars, DiagonalPlot } from "../components/charts";
import { Await, Empty, Src, Tabs, Term } from "../components/ui";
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
            {busy ? "Training" : "Train again and use it"}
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

// Within 1 point, 2 shares of right winners look the same to a coach.
const versus = (share: number, elo: number) => (Math.abs(share - elo) <= 0.01 ? "about the same as a team rating alone" : share > elo ? "more than a team rating alone" : "less than a team rating alone");

function WinAnswer({ model }: { model: WinModelVersion | null }) {
  const e = model?.evidence[0]?.classification;
  const chosen = e?.candidates.find((c) => c.name === e.selected);
  const elo = e?.baselines.test.elo;
  if (!model || !e || !chosen || !elo) return <h1>Which method picks the winner best?</h1>;
  return (
    <>
      <h1>
        The best of {e.candidates.length} methods picks the winner in{" "}
        <Src k="metrics">
          <b>{pct(chosen.test.accuracy, 1)}</b>
        </Src>{" "}
        of the games, {versus(chosen.test.accuracy, elo.accuracy)} ({pct(elo.accuracy, 1)}).
      </h1>
      <p className="sub">
        A comparison only: the win chance of the app comes from Game result. Chosen: {candidateName(e.selected)}, with {model.features.length} inputs. {e.selection_seasons ? `Chosen on ${chosenOn(e.selection_seasons, model.validation_season)}, and tested once on ${season(model.test_season)}.` : splitText(model)} We chose the lowest{" "}
        <Term k="logLoss">log loss</Term> before we saw the test season.
      </p>
    </>
  );
}

const share = (value?: number) => (value === undefined ? "-" : pct(value, 1));

function ScoreRow({ name, validation, test, spread, selected = false }: { name: string; validation: WinMetrics; test: WinMetrics; spread?: number; selected?: boolean }) {
  return (
    <tr>
      <td>
        {candidateName(name)} {selected && <span className="mint">chosen</span>}
      </td>
      <td className="r num" data-label="Log loss, earlier seasons">
        {validation.log_loss.toFixed(4)}
        {spread !== undefined && <span className="faint"> ± {spread.toFixed(3)}</span>}
      </td>
      <td className="r num" data-label="Test log loss">{test.log_loss.toFixed(4)}</td>
      <td className="r num" data-label="Right winner">{pct(test.accuracy, 1)}</td>
      <td className="r num" data-label="Precision">{share(test.precision)}</td>
      <td className="r num" data-label="Recall">{share(test.recall)}</td>
      <td className="r num" data-label="F1">{share(test.f1)}</td>
      <td className="r num" data-label="ROC AUC">{test.roc_auc.toFixed(3)}</td>
    </tr>
  );
}

// Each earlier season is scored by a model that saw only the seasons before it.
const chosenOn = (seasons: number[] | undefined, validation: number) => {
  const first = seasons?.[0];
  return seasons && first !== undefined && seasons.length > 1 ? `the mean of ${seasons.length} seasons, ${season(first)} to ${season(validation)} (± their spread)` : season(validation);
};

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
          ["curves", "Are the chances honest?"],
          ["importance", "What matters"],
        ]}
      />
      {view === "comparison" && (
        <section className="board fill">
          <table className="table fold">
            <thead>
              <tr>
                <th>Model or rule</th>
                <th className="r">Log loss, earlier seasons</th>
                <th className="r">Test log loss</th>
                <th className="r">Right winner</th>
                <th className="r">Precision</th>
                <th className="r">Recall</th>
                <th className="r">F1</th>
                <th className="r">ROC AUC</th>
              </tr>
            </thead>
            <tbody>
              {e.candidates.map((c) => (
                <ScoreRow key={c.name} name={c.name} validation={c.validation} test={c.test} spread={c.log_loss_std} selected={c.name === e.selected} />
              ))}
              {Object.entries(e.baselines.test).map(([name, test]) => {
                const validation = e.baselines.validation[name];
                return validation ? <ScoreRow key={name} name={name} validation={validation} test={test} /> : null;
              })}
            </tbody>
          </table>
          <p className="faint board-note">
            The first column is {chosenOn(e.selection_seasons, model.validation_season)}. The other columns are the test season, {season(model.test_season)}. Log loss: lower is better, and it punishes a wrong chance that was said with confidence. Precision: how often a home win that it said came true. Recall: how many of the home wins it found. F1 joins the 2. ROC AUC: 0.5 is a guess and 1 is perfect.
            {bestTest.name !== e.selected && ` ${candidateName(bestTest.name)} has the lowest loss on the test season. We chose before we saw it, so we do not switch.`}
          </p>
        </section>
      )}
      {view === "curves" && (
        <div className="settings-grid fill">
          <section className="board">
            <header>
              <h2>
                <Term k="calibration">Is a 70% really 70%?</Term>
              </h2>
              <span className="note">
                Calibration on the test: {pct(e.outcome.calibration.ece, 1)} apart on average (ECE {e.outcome.calibration.ece.toFixed(3)})
              </span>
            </header>
            <DiagonalPlot points={e.outcome.calibration.bins.map((b) => ({ x: b.predicted, y: b.observed, n: b.n }))} label="Calibration of the classifier" xLabel="win chance it said" yLabel="how often it happened" />
          </section>
          <section className="board">
            <header>
              <h2>
                <Term k="roc">Does it tell winners from losers?</Term>
              </h2>
              <span className="note">ROC curve on the test: the further above the dashed line, the better</span>
            </header>
            <DiagonalPlot points={e.outcome.roc.map(([x, y]) => ({ x, y }))} label="ROC curve of the classifier" xLabel="false alarms" yLabel="hits" dots={false} />
          </section>
        </div>
      )}
      {view === "importance" && (
        <section className="board fill">
          <header>
            <h2>What it needs most to pick a winner</h2>
            <span className="note">Permutation importance: rise of the validation log loss when the input is shuffled</span>
          </header>
          <CompareBars fromZero bestLabel="most" rows={importance.map((i) => ({ name: featureName(i.feature), value: i.mean_log_loss_increase }))} format={(v) => v.toFixed(4)} />
          <p className="faint board-note">Mean of 5 shuffles. Inputs that say nearly the same share their importance, for example the shooting of the last 5 and of the last 10 games.</p>
        </section>
      )}
    </>
  );
}
