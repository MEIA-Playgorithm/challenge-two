import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getGamePlayers, getGameRead, postPlanWinChance, type GamePlayers, type GameRead, type Lock, type PlanRequest } from "../api";
import { Priorities } from "../components/PlanControls";
import { Await, Empty, Segmented, Src, TabPanel, Tabs } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, lastName, pct } from "../lib/format";
import { draftOf, useReplay, type GamePlanState, type PlanDraft, type TriedPlan } from "../state/replay";
import { PlanClosing } from "./PlanClosing";
import { PlanGoals } from "./PlanGoals";
import { PlanHorizon } from "./PlanHorizon";
import { NEED_LABEL, PlanMatchup, Reasons } from "./PlanMatchup";
import { PlanRotation } from "./PlanRotation";
import { PlanSide } from "./PlanSide";
import { PlanSubs } from "./PlanSubs";

// Step 1 of game day: the game plan hub, laid out like a sports game's coach hub. Tabs for the matchup,
// the rotation, the strategy, the substitutions and the next 3 games; a game plan panel keeps the win
// chance, the refresh button and every plan tried.
// The predictions (AAUTIA) set the matchup needs and the first plan; the planners (PLNTDIA) build it;
// the coach changes anything and refreshes. The plan lives in the replay state.
export function PlanView() {
  const { nextGame, opponent } = useReplay();
  if (!nextGame) {
    return (
      <div className="page">
        <Empty
          title="No game left to plan"
          action={
            <Link className="btn" to="/">
              Move the replay point
            </Link>
          }
        >
          The replay point is after the last game of the season.
        </Empty>
      </div>
    );
  }
  const opp = opponent(nextGame.opponent_id);
  return <PlanLoader key={nextGame.game_id} gameId={nextGame.game_id} oppId={nextGame.opponent_id} oppCity={opp.city} home={nextGame.home} date={nextGame.date} />;
}

type GameInfo = { gameId: string; oppId: string; oppCity: string; home: boolean; date: string };

function PlanLoader(props: GameInfo) {
  const { team } = useReplay();
  const read = useResource(() => getGameRead(team.id, props.gameId), [team.id, props.gameId]);
  const roster = useResource(() => getGamePlayers(team.id, props.gameId), [team.id, props.gameId]);
  return (
    <div className="page">
      <Await r={read} what="the game plan" slowNote="The game read solves 5 plans.">
        {(r) => <Await r={roster} what="the players">{(players) => <Hub {...props} read={r} roster={players} />}</Await>}
      </Await>
    </div>
  );
}

const OPTION_LABEL: Record<GameRead["options"][number]["name"], string> = {
  matchup: "Model plan",
  balanced: "Balanced",
  scoring: "Scoring",
  rebounding: "Rebounding",
  playmaking: "Playmaking",
};

// AHP value (1/9 to 9) to the priority slider (-8 to 8).
const toSlider = (x: number) => (x >= 1 ? Math.round(x - 1) : -Math.round(1 / x - 1));

type Tab = "matchup" | "rotation" | "strategy" | "subs" | "closing" | "horizon";
const TABS = ["matchup", "rotation", "strategy", "subs", "closing", "horizon"] as const;

const sameRequest = (d: PlanDraft, r: PlanRequest) =>
  JSON.stringify([d.locks, d.profile, d.max_rotation, d.caps]) === JSON.stringify([r.locks, r.profile, r.max_rotation, r.caps]);

const LOCK_TEXT: Record<Lock, string> = { out: "out", starter: "starts", in: "can play" };

// What a plan changes against the model plan, in a few words.
function summarize(r: PlanRequest, model: PlanRequest, roster: GamePlayers): string {
  const name = (id: string) => lastName(roster.players.find((p) => p.player_id === id)?.name ?? id);
  const parts: string[] = [];
  for (const [id, lock] of Object.entries(r.locks)) if (model.locks[id] !== lock) parts.push(`${name(id)} ${LOCK_TEXT[lock]}`);
  for (const id of Object.keys(model.locks)) if (!r.locks[id]) parts.push(`${name(id)} free`);
  if (JSON.stringify(r.profile) !== JSON.stringify(model.profile)) parts.push(typeof r.profile === "string" ? r.profile : "custom weights");
  if (r.max_rotation !== model.max_rotation) parts.push(`at most ${r.max_rotation} players`);
  if (Object.keys(r.caps).length) parts.push("3-game caps");
  return parts.length ? parts.join(", ") : "same as the model plan";
}

function initialState(gameId: string, read: GameRead, roster: GamePlayers): GamePlanState {
  const model = read.options[0]!.score;
  const tried: TriedPlan[] = read.options.map((o) => ({
    label: OPTION_LABEL[o.name],
    summary: o.name === "matchup" ? "weights from the game read" : summarize(o.score.request, model.request, roster),
    score: o.score,
    pairs: o.name === "matchup" ? read.pairs.map((p) => toSlider(p.value)) : null,
    own: false,
  }));
  return { gameId, draft: draftOf(model, tried[0]!.pairs), tried, current: 0 };
}

function Hub({ gameId, oppId, oppCity, home, date, read, roster }: GameInfo & { read: GameRead; roster: GamePlayers }) {
  const { team, played, gamePlan, setGamePlan, locksCleared, dismissLocksCleared } = useReplay();
  const [params, setParams] = useSearchParams();
  const tab: Tab = (TABS as readonly string[]).includes(params.get("tab") ?? "") ? (params.get("tab") as Tab) : "matchup";
  const setTab = (t: Tab) =>
    setParams(
      (p) => {
        p.set("tab", t);
        return p;
      },
      { replace: true },
    );
  const state = gamePlan?.gameId === gameId ? gamePlan : null;
  useEffect(() => {
    if (!state) setGamePlan(() => initialState(gameId, read, roster));
  }, [state, gameId, read, roster, setGamePlan]);
  const [strategy, setStrategy] = useState<"goals" | "stats">("goals");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!state) return null;

  const { draft, tried, current } = state;
  const shown = tried[current] ?? tried[0]!;
  const model = tried[0]!;
  const dirty = !sameRequest(draft, shown.score.request);
  const own = tried.filter((t) => t.own).length;
  const win = shown.score.win_probability;
  const update = (f: (s: GamePlanState) => GamePlanState) => setGamePlan((g) => (g && g.gameId === gameId ? f(g) : g));
  const setDraft = (f: (d: PlanDraft) => PlanDraft) => update((s) => ({ ...s, draft: f(s.draft) }));

  const refresh = async () => {
    setBusy(true);
    setError(null);
    try {
      const request: PlanRequest = { locks: draft.locks, profile: draft.profile, max_rotation: draft.max_rotation, caps: draft.caps };
      const score = await postPlanWinChance(team.id, gameId, request);
      update((s) => ({
        ...s,
        tried: [...s.tried, { label: `Your plan ${own + 1}`, summary: summarize(request, model.score.request, roster), score, pairs: draft.pairs, own: true }],
        current: s.tried.length,
      }));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  const load = (i: number) => update((s) => ({ ...s, current: i, draft: draftOf(s.tried[i]!.score, s.tried[i]!.pairs) }));
  const setLock = (id: string, lock: Lock | "free") =>
    setDraft((d) => {
      const locks = { ...d.locks };
      if (lock === "free") delete locks[id];
      else locks[id] = lock;
      return { ...d, locks };
    });

  const needs = [...new Set(read.reasons.map((r) => r.need))];
  return (
    <>
      <section className="answer">
        <div>
          <h1 tabIndex={-1} id="page-title">
            {team.city} {home ? "vs" : "at"} {oppCity}:{" "}
            {win === null ? (
              <b>no plan</b>
            ) : (
              <>
                <Src k="winPlan" extra={`Plan shown: ${shown.label}.`}>
                  <b>{pct(win)}</b>
                </Src>{" "}
                to win
              </>
            )}{" "}
            <span className="dim">({shown.label}{dirty ? ", before your changes" : ""})</span>
          </h1>
          <p className="sub">
            {day(date)}, {home ? "home" : "away"}. The models say:{" "}
            <Src k="needs">{needs.length ? `play for ${needs.map((n) => NEED_LABEL[n]).join(" and ")}` : "no clear edge, play balanced"}</Src>. Change the rotation or the strategy, refresh the win
            chance.
          </p>
        </div>
      </section>

      {locksCleared && (
        <div className="notice" role="status">
          The replay point moved, so your plans for the last game were cleared.
          <button className="btn small" onClick={dismissLocksCleared}>
            OK
          </button>
        </div>
      )}

      {played === 0 && (
        <div className="notice" role="status">
          First game of the season: the rosters and the forecasts come from last season, so the plan does not know the summer trades. Lock out a player who left.
        </div>
      )}

      <div className="hub fill">
        <div className="hub-main">
          <Tabs
            id="hub"
            label="Game plan"
            value={tab}
            onChange={setTab}
            tabs={[
              ["matchup", "Matchup"],
              ["rotation", "Rotation"],
              ["strategy", "Strategy"],
              ["subs", "Substitutions"],
              ["closing", "Last quarter"],
              ["horizon", "Next games"],
            ]}
          />
          <TabPanel id="hub" value={tab}>
            {tab === "matchup" && <PlanMatchup read={read} oppId={oppId} oppCity={oppCity} home={home} />}
            {tab === "rotation" && (
              <PlanRotation gameId={gameId} shown={shown} draft={draft} setDraft={setDraft} setLock={setLock} dirty={dirty} read={read} roster={roster} />
            )}
            {tab === "strategy" && (
              <div className="strategy-tab">
                <Segmented
                  label="Strategy view"
                  value={strategy}
                  onChange={setStrategy}
                  options={[
                    { value: "goals", label: "Goals" },
                    { value: "stats", label: "Stats" },
                  ]}
                />
                {strategy === "goals" ? (
                  <PlanGoals
                    gameId={gameId}
                    request={shown.score.request}
                    onUse={(name, score) => {
                      update((s) => ({ ...s, draft: draftOf(score, s.draft.pairs), tried: [...s.tried, { label: name, summary: "chosen by your goals", score, pairs: s.draft.pairs, own: true }], current: s.tried.length }));
                      setTab("rotation");
                    }}
                  />
                ) : (
                  <div className="hub-strategy">
                    <Priorities
                      key={`${current}-${tried.length}`}
                      profile={draft.profile}
                      initialPairs={draft.pairs}
                      setProfile={(profile, pairs) => setDraft((d) => ({ ...d, profile, pairs }))}
                    >
                      <div className="replan" role="status">
                        {dirty ? (
                          <>
                            <p className="note-stale">
                              The minutes and the win chance are still the ones of {shown.label}. Plan again to use your changes.
                            </p>
                            <button className="btn small primary" onClick={refresh} disabled={busy}>
                              {busy ? "Planning" : "Plan again"}
                            </button>
                          </>
                        ) : (
                          <p className="faint">
                            {shown.label} uses these weights. They choose who plays. The win chance always counts the standard production, so favouring 1 stat does not raise it by itself.
                          </p>
                        )}
                      </div>
                    </Priorities>
                    <section className="board">
                      <header>
                        <h2>Why the model plan uses these weights</h2>
                      </header>
                      <Reasons read={read} />
                    </section>
                  </div>
                )}
              </div>
            )}
            {tab === "subs" && <PlanSubs gameId={gameId} request={shown.score.request} result={shown.score.result} roster={roster} />}
            {tab === "closing" && <PlanClosing gameId={gameId} oppCity={oppCity} />}
            {tab === "horizon" && (
              <PlanHorizon
                gameId={gameId}
                request={shown.score.request}
                planLabel={shown.label}
                onUseCaps={(caps) => {
                  setDraft((d) => ({ ...d, caps }));
                  setTab("rotation");
                }}
                onRestTonight={(ids) => {
                  ids.forEach((id) => setLock(id, "out"));
                  setTab("rotation");
                }}
              />
            )}
          </TabPanel>
        </div>

        <PlanSide tried={tried} current={current} dirty={dirty} busy={busy} error={error} refresh={refresh} load={load} read={read} oppId={oppId} oppCity={oppCity} />
      </div>
    </>
  );
}
