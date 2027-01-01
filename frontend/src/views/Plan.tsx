import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getGameRead, postPlanWinChance, type GamePlayers, type GameRead, type Lock, type PlanRequest, type PlanScore } from "../api";
import { PageFrame, PLAN_TABS, type PlanTab } from "../components/Frame";
import { Priorities } from "../components/PlanControls";
import { Await, Empty, Segmented, Src, TabPanel, Tabs } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { useRoster } from "../hooks/useRoster";
import { day, nameList, pct } from "../lib/format";
import { inDoubt } from "../lib/plans";
import { draftOf, useReplay, type GamePlanState, type PlanDraft, type TriedPlan } from "../state/replay";
import { PlanClosing } from "./PlanClosing";
import { PlanGoals } from "./PlanGoals";
import { PlanHorizon } from "./PlanHorizon";
import { PlanMatchup } from "./PlanMatchup";
import { PlanRotation } from "./PlanRotation";
import { PlanSide } from "./PlanSide";
import { PlanSubs } from "./PlanSubs";
import { changesOf, planName, playerName, RECOMMENDED, STAT_WORD, verdict } from "./planText";

// Step 1 of game day: the game plan. Tabs for the matchup, the rotation, the strategy, the substitutions, the last
// quarter and the next 3 games. The strip next to the title keeps the win chance, every plan, the button that updates
// the plan and what the last change did. The plan lives in the replay state.
export function PlanView() {
  const { team, nextGame, opponent } = useReplay();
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
  return <PlanLoader key={`${team.id} ${nextGame.game_id}`} gameId={nextGame.game_id} oppId={nextGame.opponent_id} oppCity={opp.city} oppName={opp.name} home={nextGame.home} date={nextGame.date} />;
}

type GameInfo = { gameId: string; oppId: string; oppCity: string; oppName: string; home: boolean; date: string };

function PlanLoader(props: GameInfo) {
  const { team, gamePlan } = useReplay();
  const read = useResource(() => getGameRead(team.id, props.gameId), [team.id, props.gameId]);
  const mine = gamePlan?.gameId === props.gameId ? gamePlan : null;
  const roster = useRoster(team.id, props.gameId, mine ? [mine.draft.locks, ...mine.tried.map((t) => t.score.request.locks)] : []);
  return (
    <div className="page">
      <Await r={read} what="the game plan" slowNote="The app is building 5 plans for this game." frame={<PageFrame />}>
        {(r) => <Await r={roster} what="the players" frame={<PageFrame />}>{(players) => <Hub {...props} read={r} roster={players} />}</Await>}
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

function Hub({ gameId, oppId, oppCity, oppName, home, date, read, roster }: GameInfo & { read: GameRead; roster: GamePlayers }) {
  const { team, gamePlan, setGamePlan, setPlanOf, locksCleared, dismissLocksCleared } = useReplay();
  const [params, setParams] = useSearchParams();
  const tab = PLAN_TABS.find(([t]) => t === params.get("tab"))?.[0] ?? "matchup";
  const setTab = (t: PlanTab) =>
    setParams(
      (p) => {
        p.set("tab", t);
        return p;
      },
      { replace: true },
    );
  const kept = gamePlan?.gameId === gameId ? gamePlan : null;
  const state = useMemo(() => kept ?? initialState(gameId, read), [kept, gameId, read]);
  useEffect(() => {
    if (!kept) setGamePlan(() => initialState(gameId, read));
  }, [kept, gameId, read, setGamePlan]);
  const [strategy, setStrategy] = useState<"goals" | "stats">("goals");
  const [before, setBefore] = useState<number | null>(null); // the plan before the last update
  const [moves, setMoves] = useState(0); // how many times the coach pressed a tab
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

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
  // An answer that arrives after a switch of team still goes to the plan of the team that asked for it.
  const update = (f: (s: GamePlanState) => GamePlanState) => setPlanOf(team.id, gameId, f);
  const setDraft = (f: (d: PlanDraft) => PlanDraft) => update((s) => ({ ...s, draft: f(s.draft) }));
  // Keeps a new plan of the coach in the list, shows it and compares it with the plan before it.
  const keep = (label: string, summary: string, score: PlanScore, pairs: number[] | null) => {
    setBefore(current);
    update((s) => ({ ...s, draft: draftOf(score, pairs), tried: [...s.tried, { label, summary, score, pairs, own: true }], current: s.tried.length }));
  };

  const refresh = async (locks = draft.locks, caps = draft.caps) => {
    setBusy(true);
    setError(null);
    try {
      const request: PlanRequest = { locks, profile: draft.profile, max_rotation: draft.max_rotation, caps };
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

  const limited = Object.keys(shown.score.request.caps).length > 0; // the limits can be why no plan is possible
  const doubt = inDoubt(roster.players, shown.score.request.locks);
  const needs = [...new Set(read.reasons.map((r) => r.need))];
  const side = win === null ? null : verdict(win);
  return (
    <>
      <section className="answer duo">
        <div>
          <h1 tabIndex={-1} id="page-title">
            {win === null ? (
              <>
                {team.name} {home ? "vs" : "at"} {oppName}: <b>no plan yet</b>
              </>
            ) : (
              <>
                {team.name} {home ? "vs" : "at"} {oppName}
              </>
            )}
          </h1>
          <p className="sub">
            {win !== null && (side === "close" ? `A close call, ${pct(win)} to win. ` : `${team.city} is the ${side}, ${pct(win)} to win. `)}
            {day(date)}, {home ? "at home" : "away"}. {needs.length ? <>Work on <Src k="needs">{nameList(needs.map((n) => STAT_WORD[n]))}</Src> tonight.</> : "No clear edge for either team: play your normal game."}
          </p>
        </div>
        <PlanSide
          tab={tab}
          moves={moves}
          tried={tried}
          current={current}
          fresh={before !== null}
          base={base}
          pending={pending}
          busy={busy}
          error={error}
          refresh={() => void refresh()}
          undo={() => load(current)}
          load={load}
          read={read}
          roster={roster}
          oppId={oppId}
          oppCity={oppCity}
        />
        <div className="aside">
          {win === null ? (
            <button className="btn" disabled>
              Game sheet
            </button>
          ) : (
            <Link className="btn" to="/sheet">
              Game sheet
            </Link>
          )}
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

      {win === null && (
        <div className="notice no-plan" role="alert">
          <p>
            <b>No plan is possible.</b> {doubt.length ? (shown.score.result.lock_error ?? "").replace(/ Set a player.*$/, "") : (shown.score.result.lock_error ?? "The players left cannot fill the game.")}
          </p>
          {limited && (
            <button className="btn small primary" disabled={busy} onClick={() => void refresh(shown.score.request.locks, {})}>
              {busy ? "Making the plan" : "Plan without the limits of minutes"}
            </button>
          )}
          {doubt.length > 0 && !limited && (
            <button className="btn small primary" disabled={busy} onClick={() => void refresh({ ...shown.score.request.locks, ...Object.fromEntries(doubt.map((p) => [p.player_id, "in" as const])) })}>
              {busy ? "Making the plan" : `Plan with the players in doubt (${doubt.length})`}
            </button>
          )}
          {current !== base && (
            <button className="btn small" onClick={() => load(base)}>
              Go back
            </button>
          )}
        </div>
      )}

      <div className="hub fill">
        <div className="hub-main">
          <Tabs
            id="hub"
            label="Game plan"
            value={tab}
            onChange={(t) => {
              setTab(t);
              setMoves(moves + 1);
            }}
            tabs={PLAN_TABS}
          />
          <TabPanel id="hub" value={tab}>
            {tab === "matchup" && <PlanMatchup score={shown.score} planLabel={planName(tried, current)} gameId={gameId} read={read} roster={roster} oppId={oppId} oppCity={oppCity} />}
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
                      suggested={read.priorities.weights}
                      setProfile={(profile, pairs) => setDraft((d) => ({ ...d, profile, pairs }))}
                    />
                  </div>
                )}
              </div>
            )}
            {tab === "subs" && <PlanSubs key={JSON.stringify(shown.score.request)} gameId={gameId} request={shown.score.request} result={shown.score.result} roster={roster} />}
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
      </div>
    </>
  );
}
