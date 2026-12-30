import { useSearchParams } from "react-router-dom";
import { getModels, type ModelVersion } from "../api";
import { AvailabilityRule } from "../components/AvailabilityRule";
import { ModelVersions } from "../components/ModelVersions";
import { Await, Empty, Segmented, Src, Tabs } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { ALGORITHM_NAME, season } from "../lib/format";
import { SeasonGate } from "../state/replay";
import { ModelDecisions } from "./ModelDecisions";
import { ModelEvidence } from "./ModelEvidence";
import { ModelReport } from "./ModelReport";
import { ModelWin } from "./ModelWin";
import { ModelRoles } from "./ModelRoles";

const TABS = [
  { id: "game_win", label: "Who wins" },
  { id: "player_production", label: "Player comparison" },
  { id: "starting_fives", label: "Starting fives" },
  { id: "game_result", label: "Game result" },
  { id: "availability", label: "Availability" },
  { id: "player_minutes", label: "Minutes" },
  { id: "player_performance", label: "Player stats" },
  { id: "roles", label: "Player roles" },
  { id: "decisions", label: "Decisions" },
] as const;

// The target of each model tab and the metric that judges it.
const MAIN_METRIC: Record<string, { target: string; key: string; label: string; digits: number }> = {
  game_result: { target: "home_margin", key: "mae_home_margin", label: "margin MAE", digits: 2 },
  player_minutes: { target: "minutes", key: "mae_minutes", label: "minutes MAE", digits: 2 },
  player_performance: { target: "points", key: "mae_points", label: "points MAE", digits: 2 },
};

const VIEWS = [
  { value: "results", label: "Results" },
  { value: "checks", label: "Checks" },
  { value: "versions", label: "Versions" },
] as const;
type View = (typeof VIEWS)[number]["value"];

export function ModelsView() {
  const [params, setParams] = useSearchParams();
  const tab = TABS.find((t) => t.id === params.get("model"))?.id ?? "game_result";
  const name = tab === "player_minutes" ? "player_performance" : tab; // 1 model predicts the stats and the minutes
  const view = VIEWS.find((v) => v.value === params.get("view"))?.value ?? "results";
  const setView = (v: View) =>
    setParams(
      (p) => {
        p.set("view", v);
        return p;
      },
      { replace: true },
    );
  const models = useResource(getModels, []);
  return (
    <div className="page">
      <Tabs id="models" label="Models" value={tab} onChange={(id) => setParams({ model: id })} tabs={TABS.map((t) => [t.id, t.label] as const)} />
      <div role="tabpanel" id="models-panel" aria-labelledby={`models-tab-${tab}`} style={{ display: "contents" }}>
        {tab === "game_win" ? (
          <ModelWin />
        ) : tab === "player_production" || tab === "starting_fives" ? (
          <ModelReport key={tab} family={tab} />
        ) : tab === "roles" ? (
          <SeasonGate>
            <ModelRoles />
          </SeasonGate>
        ) : tab === "decisions" ? (
          <ModelDecisions />
        ) : tab === "availability" ? (
          <AvailabilityRule />
        ) : (
          <>
            <Await r={models} what="the models">
              {(ms) => {
                const m = ms.find((x) => x.name === name);
                return m ? <ModelPage key={tab} m={m} main={MAIN_METRIC[tab]!} view={view} setView={setView} /> : <Empty title="No active version">Train a new version, then activate it.</Empty>;
              }}
            </Await>
            {/* With no active version, the versions are the only way to get one. */}
            {(view === "versions" || (models.data && !models.data.some((x) => x.name === name))) && (
              <ModelVersions key={tab} name={name} metric={MAIN_METRIC[tab]!} onActivated={models.retry} />
            )}
          </>
        )}
      </div>
    </div>
  );
}

function ModelPage({ m, main, view, setView }: { m: ModelVersion; main: (typeof MAIN_METRIC)[string]; view: View; setView: (v: View) => void }) {
  const e = m.evidence.find((x) => x.target === main.target);
  if (!e) return <Empty title="No evidence for this version. Train a new version." />;
  const test = season(m.test_season);
  const best = e.baselines.reduce((a, b) => (b.mae < a.mae ? b : a));
  const gain = Number((best.mae - (m.test[main.key] ?? 0)).toFixed(main.digits)); // above 0: the model is better
  const value = (
    <Src k="metrics">
      <b>{Math.abs(gain).toFixed(main.digits)}</b>
    </Src>
  );
  return (
    <>
      <section className="answer">
        <div>
          <h1>
            On the {test} test, {ALGORITHM_NAME[m.algorithm]}{" "}
            {gain > 0 ? (
              <>
                beats the best simple baseline ({best.name}) by {value} {main.label}.
              </>
            ) : gain < 0 ? (
              <>
                does not beat the best simple baseline ({best.name}): its {main.label} is {value} higher.
              </>
            ) : (
              <>
                ties with the best simple baseline ({best.name}) on {main.label}.
              </>
            )}
          </h1>
          <p className="sub">
            Target {main.target}. Trained on {season(m.first_season)} to {season(m.validation_season - 1)} ({m.rows.train.toLocaleString("en")} rows), validated on {season(m.validation_season)} (
            {m.rows.validation.toLocaleString("en")} rows, {main.label} {(m.validation[main.key] ?? 0).toFixed(main.digits)}), tested on {test} ({m.rows.test.toLocaleString("en")} rows).
          </p>
        </div>
        <div className="aside">
          <Segmented label="Model view" value={view} onChange={setView} options={[...VIEWS]} />
        </div>
      </section>
      {view !== "versions" && <ModelEvidence e={e} m={m} main={main} view={view} />}
    </>
  );
}
