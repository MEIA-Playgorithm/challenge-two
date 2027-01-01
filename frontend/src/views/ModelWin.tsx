import { useState } from "react";
import { activateWinModel, getWinModel, trainWinModel, type WinMetrics, type WinModelVersion } from "../api";
import { CompareBars, DiagonalPlot } from "../components/charts";
import { TabsAndCard } from "../components/Frame";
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
          <details className="upkeep" open={busy || undefined}>
            <summary>Maintenance</summary>
            <button className="btn small" disabled={busy} onClick={train}>
              {busy ? "Training" : "Train again and use it"}
            </button>
          </details>
        </div>
      </section>
      {error && <p role="alert">{error}</p>}
      <Await r={model} what="the classifiers" frame={<TabsAndCard />}>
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
        A comparison only: the win chance of the app comes from Game result. Chosen: {candidateName(e.selected)}, with {model.features.length} inputs. {splitText(model)} We chose the lowest{" "}
        <Term k="logLoss">log loss</Term> before we saw the test season.
      </p>
    </>
  );
}

function ScoreRow({ name, validation, test, selected = false, simple = false }: { name: string; validation: WinMetrics; test: WinMetrics; selected?: boolean; simple?: boolean }) {
  return (
    <tr>
      <td>
        {candidateName(name)} {selected && <span className="mint">chosen</span>}
        {simple && <span className="faint">simple rule</span>}
      </td>
      <td className="r num" data-label="Validation log loss">{validation.log_loss.toFixed(4)}</td>
      <td className="r num" data-label="Test log loss">{test.log_loss.toFixed(4)}</td>
      <td className="r num" data-label="Right">{pct(test.accuracy, 1)}</td>
      <td className="r num" data-label="Brier score">{test.brier_score.toFixed(4)}</td>
      <td className="r num" data-label="ROC AUC">{test.roc_auc.toFixed(3)}</td>
    </tr>
  );
}

const WINNER = {
  right: "Right winner",
  calibration: "Is a 70% really 70%?",
  x: "win chance it said",
  y: "how often it happened",
  roc: "Does it tell winners from losers?",
  importance: "What it needs most to pick a winner",
};

// The evidence of a classifier: of the winner, or of who plays.
export function WinBoards({ model, words = WINNER }: { model: WinModelVersion; words?: typeof WINNER }) {
  const [view, setView] = useState("comparison");
  const [all, setAll] = useState(false); // the chosen method and the simple rules come first
  const e = model.evidence[0]?.classification;
  if (!e) return <Empty title="No classifier evidence. Train a version." />;
  const importance = [...e.validation_importance].sort((a, b) => b.mean_log_loss_increase - a.mean_log_loss_increase).slice(0, 8);
  const chosen = e.candidates.find((c) => c.name === e.selected);
  const others = e.candidates.filter((c) => c !== chosen);
  const bestTest = e.candidates.reduce((a, b) => (b.test.log_loss < a.test.log_loss ? b : a));
  return (
    <>
      <Tabs
        id="win-evidence"
        label="Classifier evidence"
        value={view}
        onChange={setView}
        tabs={[
          ["comparison", "Results"],
          ["details", "Details"],
        ]}
      />
      {view === "comparison" && (
        <div className="settings-grid fill">
        <section className="board">
          <header>
            <h2>Against simple rules</h2>
          </header>
          <table className="table fold">
            <thead>
              <tr>
                <th>Model or rule</th>
                <th className="r">Validation log loss</th>
                <th className="r">Test log loss</th>
                <th className="r">{words.right}</th>
                <th className="r">Brier score</th>
                <th className="r">ROC AUC</th>
              </tr>
            </thead>
            <tbody>
              {chosen && <ScoreRow name={chosen.name} validation={chosen.validation} test={chosen.test} selected />}
              {Object.entries(e.baselines.test).map(([name, test]) => {
                const validation = e.baselines.validation[name];
                return validation ? <ScoreRow key={name} name={name} validation={validation} test={test} simple /> : null;
              })}
              {all && others.map((c) => <ScoreRow key={c.name} name={c.name} validation={c.validation} test={c.test} />)}
            </tbody>
          </table>
          {others.length > 0 && (
            <button className="btn small trust-more" aria-expanded={all} onClick={() => setAll(!all)}>
              {all ? "Hide the other methods" : `Show the ${others.length} other methods we tried`}
            </button>
          )}
          <p className="faint board-note">
            Validation: {season(model.validation_season)}, used to choose. Test: {season(model.test_season)}. Log loss and Brier score: lower is better, and they punish a wrong chance that was said with confidence. ROC AUC: 0.5 is a guess and 1 is perfect.
            {bestTest.name !== e.selected && ` ${candidateName(bestTest.name)} has the lowest loss on the test season. We chose before we saw it, so we do not switch.`}
          </p>
        </section>
          <section className="board">
            <header>
              <h2>
                <Term k="calibration">{words.calibration}</Term>
              </h2>
              <span className="note">
                Calibration on the test: {pct(e.outcome.calibration.ece, 1)} apart on average (ECE {e.outcome.calibration.ece.toFixed(3)})
              </span>
            </header>
            <DiagonalPlot points={e.outcome.calibration.bins.map((b) => ({ x: b.predicted, y: b.observed, n: b.n }))} label="Calibration of the classifier" xLabel={words.x} yLabel={words.y} />
            <p className="faint board-note">A dot on the line is a perfect chance. A larger dot has more cases.</p>
          </section>
        </div>
      )}
      {view === "details" && (
        <div className="settings-grid fill">
          <section className="board">
            <header>
              <h2>
                <Term k="roc">{words.roc}</Term>
              </h2>
              <span className="note">ROC curve on the test: the further above the dashed line, the better</span>
            </header>
            <DiagonalPlot points={e.outcome.roc.map(([x, y]) => ({ x, y }))} label="ROC curve of the classifier" xLabel="false alarms" yLabel="hits" dots={false} />
          </section>
        <section className="board">
          <header>
            <h2>{words.importance}</h2>
            <span className="note">Permutation importance: rise of the validation log loss when the input is shuffled</span>
          </header>
          <CompareBars fromZero bestLabel="most" rows={importance.map((i) => ({ name: featureName(i.feature), value: i.mean_log_loss_increase }))} format={(v) => v.toFixed(4)} />
          <p className="faint board-note">Mean of 5 shuffles. Inputs that say nearly the same share their importance.</p>
        </section>
        </div>
      )}
    </>
  );
}
