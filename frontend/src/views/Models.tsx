import { useSearchParams } from "react-router-dom";
import { getModels, type ModelVersion } from "../api";
import { AvailabilityRule } from "../components/AvailabilityRule";
import { ModelVersions } from "../components/ModelVersions";
import { HeadAndCards } from "../components/Frame";
import { Await, Empty, Segmented, Src, Tabs } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { season } from "../lib/format";
import { baselineName, compareErrors } from "../lib/models";
import { SeasonGate } from "../state/replay";
import { ModelDecisions } from "./ModelDecisions";
import { ModelEvidence } from "./ModelEvidence";
import { ModelOverview } from "./ModelOverview";
import { ModelReport } from "./ModelReport";
import { ModelWin } from "./ModelWin";
import { ModelRoles } from "./ModelRoles";

// The page has 4 groups. Each technical part keeps its own address (?model=).
const GROUPS = [
  { id: "overview", label: "Can I trust it?", parts: [] },
  {
    id: "predictions",
    label: "Predictions",
    parts: [
      { value: "game_result", label: "Who wins" },
      { value: "player_performance", label: "Player stats" },
      { value: "player_minutes", label: "Minutes" },
      { value: "starting_fives", label: "Starting fives", more: true },
      { value: "game_win", label: "Winner", more: true },
      { value: "player_production", label: "Stats", more: true },
    ],
  },
  { id: "decisions", label: "Decisions", parts: [{ value: "decisions", label: "Plans and substitutions" }] },
  {
    id: "rules",
    label: "Who plays",
    parts: [
      { value: "availability", label: "Who will play?" },
      { value: "roles", label: "Player roles" },
    ],
  },
] as const;

// The target of each model tab, the metric that judges it and the plain words for both.
export type MainMetric = {
  target: string;
  key: string;
  label: string; // the error, for the tables
  unit: string;
  digits: number;
  what: string; // what the model predicts
  use: string; // where the app uses it
};
const MAIN_METRIC: Record<string, MainMetric> = {
  game_result: {
    target: "home_margin",
    key: "mae_home_margin",
    label: "margin error",
    unit: "points",
    digits: 2,
    what: "the final margin of a game",
    use: "Every win chance in the app comes from this margin.",
  },
  player_minutes: {
    target: "minutes",
    key: "mae_minutes",
    label: "minutes error",
    unit: "minutes",
    digits: 2,
    what: "a player's minutes",
    use: "The plan starts from these minutes.",
  },
  player_performance: {
    target: "points",
    key: "mae_points",
    label: "points error",
    unit: "points",
    digits: 2,
    what: "a player's points",
    use: "The plan uses his points, rebounds and assists to share the minutes.",
  },
};

const VIEWS = [
  { value: "results", label: "Results" },
  { value: "checks", label: "Checks" },
  { value: "versions", label: "Versions" },
] as const;
type View = (typeof VIEWS)[number]["value"];

export function ModelsView() {
  const [params, setParams] = useSearchParams();
  const group = GROUPS.find((g) => g.parts.some((x) => x.value === params.get("model"))) ?? GROUPS[0];
  const tab = group.parts.find((x) => x.value === params.get("model"))?.value ?? "overview";
  const parts: readonly { value: string; label: string; more?: boolean }[] = group.parts;
  const main = parts.filter((x) => !x.more);
  const more = parts.filter((x) => x.more);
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
      <div className="trust-nav">
        <Tabs
          id="models"
          label="Models"
          value={group.id}
          onChange={(id) => {
            const first = GROUPS.find((g) => g.id === id)?.parts[0];
            setParams(first ? { model: first.value } : {});
          }}
          tabs={GROUPS.map((g) => [g.id, g.label] as const)}
        />
        {main.length > 1 && (
          <Segmented
            label={group.label}
            value={more.some((x) => x.value === tab) ? "more" : tab}
            onChange={(id) => setParams({ model: id === "more" ? more[0]!.value : id })}
            options={[...main, ...(more.length ? [{ value: "more", label: "More models" }] : [])]}
          />
        )}
        {more.some((x) => x.value === tab) && <Segmented small label="More models" value={tab} onChange={(id) => setParams({ model: id })} options={more} />}
      </div>
      <div role="tabpanel" id="models-panel" aria-labelledby={`models-tab-${group.id}`} style={{ display: "contents" }}>
        {tab === "overview" ? (
          <ModelOverview />
        ) : tab === "game_win" ? (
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
            <Await r={models} what="the models" frame={<HeadAndCards tall={58} className="models-results" n={name === "game_result" ? 4 : 3} />}>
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

const WORDS = {
  better: "closer than the best simple rule",
  same: "about the same as the best simple rule",
  worse: "worse than the best simple rule",
};

function ModelPage({ m, main, view, setView }: { m: ModelVersion; main: MainMetric; view: View; setView: (v: View) => void }) {
  const e = m.evidence.find((x) => x.target === main.target);
  if (!e) return <Empty title="No evidence for this version. Train a new version." />;
  const error = m.test[main.key] ?? 0;
  const best = e.baselines.reduce((a, b) => (b.mae < a.mae ? b : a));
  return (
    <>
      <section className="answer">
        <div>
          <h1>
            On {main.what}, it is off by{" "}
            <Src k="metrics">
              <b>{error.toFixed(1)}</b>
            </Src>{" "}
            {main.unit} on average, {WORDS[compareErrors(error, best.mae)]} ({best.mae.toFixed(1)}).
          </h1>
          <p className="sub">
            {main.use} Simple rule: {baselineName(best.name).toLowerCase()}. Tested on {m.rows.test.toLocaleString("en")} {main.target === "home_margin" ? "games" : "player games"} of {season(m.test_season)}.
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
