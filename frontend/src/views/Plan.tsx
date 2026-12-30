import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getGameRead, postPlanWinChance, type GamePlayers, type GameRead, type Lock, type PlanRequest, type PlanScore } from "../api";
import { Priorities } from "../components/PlanControls";
import { Await, Empty, Segmented, Src, TabPanel, Tabs } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { useRoster } from "../hooks/useRoster";
import { day, nameList, pct } from "../lib/format";
import { draftOf, useReplay, type GamePlanState, type PlanDraft, type TriedPlan } from "../state/replay";
import { PlanClosing } from "./PlanClosing";
import { PlanGoals } from "./PlanGoals";
import { PlanHorizon } from "./PlanHorizon";
import { Needs, PlanMatchup, SuggestedMix } from "./PlanMatchup";
import { PlanRotation } from "./PlanRotation";
import { PlanSide } from "./PlanSide";
import { PlanSubs } from "./PlanSubs";
import { changesOf, planName, playerName, pointsBetween, RECOMMENDED, STAT_WORD, verdict } from "./planText";

// Step 1 of game day: the game plan. Tabs for the matchup, the rotation, the strategy, the substitutions, the last
// quarter and the next 3 games. The card on the right keeps the win chance, the button that updates the plan, what the
// last change did and every plan. The plan lives in the replay state.
export function PlanView() {
  const { nextGame, opponent } = useReplay();
  if (!nextGame) {
    return (
      <div className="page">
        <Empty
          title="No game left to plan"
          action={
            <Link className="btn" to="/">
              Choose an earlier day
            </Link>
          }
        >
          The season is over on the day you chose.
        </Empty>
      </div>
    );
  }
  const opp = opponent(nextGame.opponent_id);
  return <PlanLoader key={nextGame.game_id} gameId={nextGame.game_id} oppId={nextGame.opponent_id} oppCity={opp.city} home={nextGame.home} date={nextGame.date} />;
}

type GameInfo = { gameId: string; oppId: string; oppCity: string; home: boolean; date: string };

function PlanLoader(props: GameInfo) {
  const { team, gamePlan } = useReplay();
  const read = useResource(() => getGameRead(team.id, props.gameId), [team.id, props.gameId]);
  const mine = gamePlan?.gameId === props.gameId ? gamePlan : null;
  const roster = useRoster(team.id, props.gameId, mine ? [mine.draft.locks, ...mine.tried.map((t) => t.score.request.locks)] : []);
  return (
    <div className="page">
      <Await r={read} what="the game plan" slowNote="The app is building 5 plans for this game.">
        {(r) => <Await r={roster} what="the players">{(players) => <Hub {...props} read={r} roster={players} />}</Await>}
      </Await>
    </div>
  );
}

const OPTION_LABEL: Record<GameRead["options"][number]["name"], string> = {
  matchup: RECOMMENDED,
  balanced: "Balanced",
  scoring: "More scoring",
  rebounding: "More rebounding",
  playmaking: "More passing",
};

// A pair answer (1/9 to 9) to the priority slider (-8 to 8).
const toSlider = (x: number) => (x >= 1 ? Math.round(x - 1) : -Math.round(1 / x - 1));

type Tab = "matchup" | "rotation" | "strategy" | "subs" | "closing" | "horizon";
const TABS = ["matchup", "rotation", "strategy", "subs", "closing", "horizon"] as const;

const sameRequest = (d: PlanDraft, r: PlanRequest) =>
  JSON.stringify([d.locks, d.profile, d.max_rotation, d.caps]) === JSON.stringify([r.locks, r.profile, r.max_rotation, r.caps]);

function initialState(gameId: string, read: GameRead): GamePlanState {
  const tried: TriedPlan[] = read.options.map((o) => ({
    label: OPTION_LABEL[o.name],
    summary: "",
    score: o.score,
    pairs: o.name === "matchup" ? read.pairs.map((p) => toSlider(p.value)) : null,
    own: false,
  }));
  return { gameId, draft: draftOf(tried[0]!.score, tried[0]!.pairs), tried, current: 0 };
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
    if (!state) setGamePlan(() => initialState(gameId, read));
  }, [state, gameId, read, setGamePlan]);
  const [strategy, setStrategy] = useState<"goals" | "stats">("goals");
  const [before, setBefore] = useState<number | null>(null); // the plan before the last update
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!state) return null;

  const { draft, tried, current } = state;
  const shown = tried[current] ?? tried[0]!;
  const dirty = !sameRequest(draft, shown.score.request);
  const name = playerName(roster);
  const joined = (id: string) => roster.players.some((p) => p.player_id === id && p.joined);
  const pending = dirty ? changesOf(draft, shown.score.request, name, joined) : [];
  // Compare with the plan before the last update, or else with the recommended plan.
  const base = before !== null && before !== current && tried[before] ? before : 0;
  const own = tried.filter((t) => t.own && t.label.startsWith("Your plan")).length;
  const win = shown.score.win_probability;
  const baseWin = tried[base]!.score.win_probability;
  const moved = win === null || baseWin === null ? 0 : pointsBetween(win, baseWin);
  const update = (f: (s: GamePlanState) => GamePlanState) => setGamePlan((g) => (g && g.gameId === gameId ? f(g) : g));
  const setDraft = (f: (d: PlanDraft) => PlanDraft) => update((s) => ({ ...s, draft: f(s.draft) }));
  // Keeps a new plan of the coach in the list, shows it and compares it with the plan before it.
  const keep = (label: string, summary: string, score: PlanScore, pairs: number[] | null) => {
    setBefore(current);
    update((s) => ({ ...s, draft: draftOf(score, pairs), tried: [...s.tried, { label, summary, score, pairs, own: true }], current: s.tried.length }));
  };

  const refresh = async () => {
    setBusy(true);
    setError(null);
    try {
      const request: PlanRequest = { locks: draft.locks, profile: draft.profile, max_rotation: draft.max_rotation, caps: draft.caps };
      const score = await postPlanWinChance(team.id, gameId, request);
      keep(`Your plan ${own + 1}`, changesOf(request, tried[0]!.score.request, name, joined).join(", ") || "Same choices as the recommended plan", score, draft.pairs);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  const load = (i: number) => {
    setBefore(null);
    setError(null);
    update((s) => ({ ...s, current: i, draft: draftOf(s.tried[i]!.score, s.tried[i]!.pairs) }));
  };
  const setLock = (id: string, lock: Lock | "free") =>
    setDraft((d) => {
      const locks = { ...d.locks };
      if (lock === "free") delete locks[id];
      else locks[id] = lock;
      return { ...d, locks };
    });

  const needs = [...new Set(read.reasons.map((r) => r.need))];
  const side = win === null ? null : verdict(win);
  return (
    <>
      <section className="answer">
        <div>
          <h1 tabIndex={-1} id="page-title">
            {win === null ? (
              <>
                {team.city} {home ? "vs" : "at"} {oppCity}: <b>no plan yet</b>
              </>
            ) : (
              <>
                {side === "close" ? `${team.city} ${home ? "vs" : "at"} ${oppCity} is a close call` : `${team.city} is the ${side} ${home ? "against" : "at"} ${oppCity}`}:{" "}
                <Src k="winPlan">
                  <b>{pct(win, moved !== 0 && Math.abs(moved) < 1 ? 1 : 0)}</b>
                </Src>{" "}
                to win
                {dirty ? (
                  <span className="plan-old"> before your changes</span>
                ) : (
                  moved !== 0 && (
                    <span className={`plan-moved ${moved > 0 ? "mint" : "ball"}`}>
                      {" "}
                      {moved > 0 ? "▲" : "▼"} {Math.abs(moved).toFixed(1)} points
                    </span>
                  )
                )}
              </>
            )}
          </h1>
          <p className="sub">
            {day(date)}, {home ? "at home" : "away"}. {needs.length ? <>Work on <Src k="needs">{nameList(needs.map((n) => STAT_WORD[n]))}</Src> tonight.</> : "No clear edge for either team: play your normal game."}
          </p>
        </div>
        <div className="aside">
          <Link className="btn" to="/sheet">
            Print the game sheet
          </Link>
        </div>
      </section>

      {locksCleared && (
        <div className="notice" role="status">
          You moved to another day, so your plans for the last game were cleared.
          <button className="btn small" onClick={dismissLocksCleared}>
            OK
          </button>
        </div>
      )}

      {played === 0 && (
        <div className="notice" role="status">
          First game of the season: the players come from last season, so the app does not know the summer trades. Set a player who left to Out.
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
            {tab === "matchup" && <PlanMatchup gameId={gameId} read={read} roster={roster} oppId={oppId} oppCity={oppCity} />}
            {tab === "rotation" && (
              <PlanRotation gameId={gameId} shown={shown} before={current === base ? null : tried[base]!.score} draft={draft} setDraft={setDraft} setLock={setLock} dirty={dirty} read={read} roster={roster} />
            )}
            {tab === "strategy" && (
              <div className="strategy-tab">
                <Segmented
                  label="Choose by"
                  value={strategy}
                  onChange={setStrategy}
                  options={[
                    { value: "goals", label: "What matters tonight" },
                    { value: "stats", label: "Style of play" },
                  ]}
                />
                {strategy === "goals" ? (
                  <PlanGoals
                    gameId={gameId}
                    shown={shown.score}
                    dirty={dirty}
                    onUse={(label, score) => {
                      keep(label, "Chosen in Strategy", score, shown.pairs);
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
                    />
                    <section className="board">
                      <header>
                        <h2>What the app suggests tonight</h2>
                      </header>
                      <Needs read={read} />
                      <h3 className="plan-h3">So the recommended plan counts</h3>
                      <SuggestedMix read={read} />
                      <p className="faint plan-small" style={{ marginTop: 10 }}>
                        The style changes who plays. It does not raise the win chance by itself.
                      </p>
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
                planLabel={planName(tried, current)}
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

        <PlanSide
          tried={tried}
          current={current}
          fresh={before !== null}
          base={base}
          pending={pending}
          busy={busy}
          error={error}
          refresh={refresh}
          undo={() => load(current)}
          load={load}
          read={read}
          roster={roster}
          oppId={oppId}
          oppCity={oppCity}
        />
      </div>
    </>
  );
}
