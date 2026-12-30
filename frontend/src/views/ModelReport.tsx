import { useState } from "react";
import { activateReportModel, getReportModel, trainReportModel, type ReportFamily, type ReportModel } from "../api";
import { Await, Empty, Tabs } from "../components/ui";
import { useResource } from "../hooks/useResource";

export function ModelReport({ family }: { family: ReportFamily }) {
  const resource = useResource(() => getReportModel(family), [family]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function train() {
    setBusy(true);
    setError("");
    try {
      const model = await trainReportModel(family);
      await activateReportModel(family, model.version);
      resource.retry();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Training failed");
    } finally {
      setBusy(false);
    }
  }
  return <>
    <section className="answer"><div><h1>{family === "starting_fives" ? "Starting-five associations" : "Player production comparison"}</h1>
      <p className="sub">Settings are fixed before test scoring. The planner's margin and minutes models remain separate.</p></div>
      <button className="btn" disabled={busy} onClick={train}>{busy ? "Training..." : "Train and activate"}</button></section>
    {error && <p role="alert">{error}</p>}
    <Await r={resource} what="the report model">{model => <ReportBoards model={model} />}</Await>
  </>;
}

function ReportBoards({ model }: { model: ReportModel }) {
  const [view, setView] = useState("comparison");
  const evidence = model.evidence[0]?.production ?? model.evidence[0]?.lineups;
  if (!evidence) return <Empty title="No report comparison evidence. Train a version." />;
  const lineups = model.name === "starting_fives";
  const metric = lineups ? "rmse_home_margin" : "mean_mae";
  const players = (evidence.coefficients ?? []).filter(c => c.feature.startsWith("player:")).sort((a, b) => b.value - a.value);
  const extremes = players.length <= 12 ? players : [...players.slice(0, 6), ...players.slice(-6)];
  return <>
    <p className="sub">Selected {evidence.selected} using {evidence.selection_metric}. Train {model.rows.train}, validation {model.rows.validation}, refit {model.rows.final}, test {model.rows.test}. {evidence.scope}</p>
    {lineups && <Tabs id="lineup-evidence" label="Starting-five evidence" value={view} onChange={setView}
      tabs={[["comparison", "Comparison"], ["coverage", "Coverage"], ["coefficients", "Player coefficients"]]} />}
    <section className="board fill">
      {view === "comparison" && <table className="table fold"><thead><tr><th>Candidate</th><th>Validation {lineups ? "RMSE" : "mean MAE"}</th><th>Test {lineups ? "RMSE" : "mean MAE"}</th></tr></thead><tbody>
        {evidence.candidates.map(c => <tr key={c.name}><td data-label="Candidate">{c.name}{c.name === evidence.selected ? " (selected)" : ""}</td><td data-label="Validation">{c.validation[metric]?.toFixed(3)}</td><td data-label="Test">{c.test[metric]?.toFixed(3)}</td></tr>)}
      </tbody></table>}
      {!lineups && <table className="table fold"><thead><tr><th>Target</th><th>Selected test MAE</th><th>Last-10 test MAE</th></tr></thead><tbody>
        {["points", "rebounds_total", "assists"].map(target => <tr key={target}><td data-label="Target">{target}</td><td data-label="Selected MAE">{evidence.candidates.find(c => c.name === evidence.selected)?.test[`mae_${target}`]?.toFixed(3)}</td><td data-label="Last-10 MAE">{evidence.candidates.find(c => c.name === "last10_mean")?.test[`mae_${target}`]?.toFixed(3)}</td></tr>)}
      </tbody></table>}
      {view === "coverage" && <><p className="sub">2021-22 has missing starter records. A game needs five distinct starters per side.</p><table className="table fold"><thead><tr><th>Season start</th><th>Accepted</th><th>Excluded</th></tr></thead><tbody>
        {evidence.coverage?.map(c => <tr key={c.season_start}><td data-label="Season">{c.season_start}</td><td data-label="Accepted">{c.accepted}</td><td data-label="Excluded">{c.excluded}</td></tr>)}
      </tbody></table></>}
      {view === "coefficients" && <><p className="sub">Associations in full-game margin points. Positive beta favours a player's team on either side. They are not causal values. Fitted through season {evidence.training_last_season} ({evidence.training_last_day}). Unknown players are omitted.</p>
        {extremes.length ? <table className="table fold"><thead><tr><th>Player ID</th><th>Beta (points)</th></tr></thead><tbody>{extremes.map(c => <tr key={c.feature}><td data-label="Player">{c.feature.slice(7)}</td><td data-label="Beta">{c.value.toFixed(3)}</td></tr>)}</tbody></table> : <Empty title="The selected baseline has no player coefficients." />}</>}
    </section>
  </>;
}
