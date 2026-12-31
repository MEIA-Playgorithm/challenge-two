import { useState } from "react";
import { activateReportModel, getLineupRanking, getReportModel, trainReportModel, type RankedPlayer, type ReportEvidence, type ReportFamily, type ReportModel } from "../api";
import { Cards, TabsAndCard } from "../components/Frame";
import { Await, Empty, Src, Tabs } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { season, signed } from "../lib/format";
import { candidateName, compareErrors, splitText, TARGET_NAME } from "../lib/models";

const BASELINE: Record<ReportFamily, string> = { player_production: "last10_mean", starting_fives: "home_mean" };

// The comparisons of the player production and of the starting fives. Page: Models (Player comparison, Starting fives).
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
  return (
    <>
      <section className="answer">
        <div>
          <ReportAnswer family={family} model={resource.data} />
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
      <Await r={resource} what="the model comparison" frame={family === "starting_fives" ? <TabsAndCard /> : <Cards />}>
        {(model) => <ReportBoards model={model} />}
      </Await>
    </>
  );
}

const evidenceOf = (model: ReportModel) => model.evidence[0]?.production ?? model.evidence[0]?.lineups;
const metricOf = (model: ReportModel) => (model.name === "starting_fives" ? "rmse_home_margin" : "mean_mae");

function ReportAnswer({ family, model }: { family: ReportFamily; model: ReportModel | null }) {
  const lineups = family === "starting_fives";
  const evidence = model ? evidenceOf(model) : undefined;
  const chosen = evidence?.candidates.find((c) => c.name === evidence.selected);
  const baseline = evidence?.candidates.find((c) => c.name === BASELINE[family]);
  if (!model || !evidence || !chosen || !baseline) return <h1>{lineups ? "What do the 10 starters say about the margin?" : "Which method predicts a player best?"}</h1>;
  const metric = metricOf(model);
  const error = chosen.test[metric] ?? 0;
  const simple = baseline.test[metric] ?? 0;
  const verdict = compareErrors(error, simple);
  const digits = lineups ? 2 : 3;
  return (
    <>
      <h1>
        {lineups ? "The 10 starters alone say " : "The best method is "}
        {lineups
          ? verdict === "worse"
            ? "nothing useful about the margin."
            : verdict === "same"
              ? "very little about the margin."
              : "something about the margin, but not much."
          : verdict === "same"
            ? "about as good as the average of the last 10 games."
            : verdict === "better"
              ? "closer than the average of the last 10 games."
              : "worse than the average of the last 10 games."}
      </h1>
      <p className="sub">
        {lineups
          ? "Used for: a small push when the plan chooses the starters. Each player gets the points of margin that go with starting him. That is a link and not a cause."
          : "A comparison of methods for points, rebounds and assists. The app predicts with Player stats, which also gives the minutes."}{" "}
        {candidateName(evidence.selected)}: {lineups ? "typical error (RMSE)" : "average error"} <Src k="metrics">{error.toFixed(digits)}</Src> against {simple.toFixed(digits)}. {splitText(model)}
      </p>
    </>
  );
}

function ReportBoards({ model }: { model: ReportModel }) {
  const [view, setView] = useState("comparison");
  const evidence = evidenceOf(model);
  if (!evidence) return <Empty title="No comparison evidence. Train a version." />;
  const lineups = model.name === "starting_fives";
  return (
    <>
      {lineups && (
        <Tabs
          id="lineup-evidence"
          label="Starting-five evidence"
          value={view}
          onChange={setView}
          tabs={[
            ["comparison", "Comparison"],
            ["coefficients", "Player by player"],
            ["coverage", "Games used"],
          ]}
        />
      )}
      {!lineups ? (
        <div className="settings-grid fill">
          <Candidates evidence={evidence} metric={metricOf(model)} label="mean error" />
          <Targets evidence={evidence} />
        </div>
      ) : view === "comparison" ? (
        <Candidates evidence={evidence} metric={metricOf(model)} label="error (RMSE, points)" />
      ) : view === "coverage" ? (
        <Coverage evidence={evidence} />
      ) : (
        <Coefficients version={model.version} />
      )}
    </>
  );
}

function Candidates({ evidence, metric, label }: { evidence: ReportEvidence; metric: string; label: string }) {
  return (
    <section className="board fill">
      <header>
        <h2>What we compared</h2>
        <span className="note">Lower is better</span>
      </header>
      <table className="table fold">
        <thead>
          <tr>
            <th>Model or rule</th>
            <th className="r">Validation {label}</th>
            <th className="r">Test {label}</th>
          </tr>
        </thead>
        <tbody>
          {evidence.candidates.map((c) => (
            <tr key={c.name}>
              <td>
                {candidateName(c.name)} {c.name === evidence.selected && <span className="mint">chosen</span>}
              </td>
              <td className="r num" data-label={`Validation ${label}`}>{c.validation[metric]?.toFixed(3)}</td>
              <td className="r num" data-label={`Test ${label}`}>{c.test[metric]?.toFixed(3)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function Targets({ evidence }: { evidence: ReportEvidence }) {
  const error = (name: string, target: string) => evidence.candidates.find((c) => c.name === name)?.test[`mae_${target}`]?.toFixed(3);
  return (
    <section className="board">
      <header>
        <h2>Each statistic</h2>
        <span className="note">Mean error on the test season</span>
      </header>
      <table className="table fold">
        <thead>
          <tr>
            <th>Statistic</th>
            <th className="r">Chosen model</th>
            <th className="r">Last 10 games</th>
          </tr>
        </thead>
        <tbody>
          {["points", "rebounds_total", "assists"].map((target) => (
            <tr key={target}>
              <td>{TARGET_NAME[target]}</td>
              <td className="r num" data-label="Chosen model">{error(evidence.selected, target)}</td>
              <td className="r num" data-label="Last 10 games">{error("last10_mean", target)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="faint board-note">The last 10 games already say most of what a box score can say about the next one.</p>
    </section>
  );
}

function Coverage({ evidence }: { evidence: ReportEvidence }) {
  return (
    <section className="board fill">
      <table className="table fold">
        <thead>
          <tr>
            <th>Season</th>
            <th className="r">Games used</th>
            <th className="r">Games left out</th>
          </tr>
        </thead>
        <tbody>
          {evidence.coverage?.map((c) => (
            <tr key={c.season_start}>
              <td>{season(c.season_start)}</td>
              <td className="r num" data-label="Games used">{c.accepted < c.excluded / 100 ? "not used" : c.accepted.toLocaleString("en")}</td>
              <td className="r num" data-label="Games left out">{c.excluded.toLocaleString("en")}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="faint board-note">A game needs 5 different starters on each side. The source has no complete starters for 2021-22.</p>
    </section>
  );
}

function Coefficients({ version }: { version: number }) {
  const ranking = useResource(getLineupRanking, [version]);
  return (
    <Await r={ranking} what="the coefficients of the players" frame={<Cards />}>
      {(r) => (
        <div className="settings-grid fill">
          <Ranking title="Teams do best with him as a starter" note={`Points of margin. ${r.players} players, seasons to ${season(r.last_season)}`} players={r.highest} />
          <Ranking title="And worst" note="It can also mean a weak team, not a weak player" players={r.lowest} />
        </div>
      )}
    </Await>
  );
}

function Ranking({ title, note, players }: { title: string; note: string; players: RankedPlayer[] }) {
  return (
    <section className="board">
      <header>
        <h2>{title}</h2>
        <span className="note">{note}</span>
      </header>
      {players.length ? (
        <table className="table">
          <tbody>
            {players.map((p) => (
              <tr key={p.player_id}>
                <td>{p.name}</td>
                <td className="r num">{signed(p.coefficient, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <Empty title="No player to show." />
      )}
    </section>
  );
}
