import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  MY_TEAM_ID,
  getGamePlayers,
  getGameRead,
  postPlanWinChance,
  type GamePlayers,
  type GameRead,
  type Lock,
  type PlanScore,
  type PlanScoreRequest,
  type Stat,
} from "../api";
import { DriverBars, WinBar } from "../components/charts";
import { Court } from "../components/Court";
import { MinutesTable, Priorities } from "../components/PlanControls";
import { Await, Empty, Src, TabPanel, Tabs, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, lastName, pct, signed } from "../lib/format";
import { draftOf, useReplay, type GamePlanState, type PlanDraft, type TriedPlan } from "../state/replay";
import { PlanHorizon } from "./PlanHorizon";
import { PlanSubs } from "./PlanSubs";

// Step 1 of game day: the game plan hub, laid out like a sports game's coach hub. Tabs for the matchup,
// the rotation, the strategy, the substitutions and the next 3 games; a game plan panel keeps the win
// chance, the refresh button, every plan tried and the one Play button.
// The predictions (AAUTIA) set the matchup needs and the first plan; the planners (PLNTDIA) build it;
// the coach changes anything and refreshes. The plan lives in the replay state, so Game and Review read it.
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
  return <PlanLoader key={nextGame.game_id} gameId={nextGame.game_id} oppCity={opp.city} home={nextGame.home} date={nextGame.date} />;
}

type GameInfo = { gameId: string; oppCity: string; home: boolean; date: string };

function PlanLoader(props: GameInfo) {
  const read = useResource(() => getGameRead(MY_TEAM_ID, props.gameId), [props.gameId]);
  const roster = useResource(() => getGamePlayers(MY_TEAM_ID, props.gameId), [props.gameId]);
  return (
    <div className="page">
      <Await r={read} what="the game plan" slowNote="The game read solves 5 plans.">
        {(r) => <Await r={roster} what="the players">{(players) => <Hub {...props} read={r} roster={players} />}</Await>}
      </Await>
    </div>
  );
}

const NEED_LABEL: Record<Stat, string> = { points: "scoring", rebounds: "rebounding", assists: "passing" };
const OPTION_LABEL: Record<GameRead["options"][number]["name"], string> = {
  matchup: "Model plan",
  balanced: "Balanced",
  scoring: "Scoring",
  rebounding: "Rebounding",
  playmaking: "Playmaking",
};

// AHP value (1/9 to 9) to the priority slider (-8 to 8).
const toSlider = (x: number) => (x >= 1 ? Math.round(x - 1) : -Math.round(1 / x - 1));

type Tab = "matchup" | "rotation" | "strategy" | "subs" | "horizon";
const TABS = ["matchup", "rotation", "strategy", "subs", "horizon"] as const;

const sameRequest = (d: PlanDraft, r: PlanScoreRequest) =>
  JSON.stringify([d.locks, d.profile, d.max_rotation, d.caps ?? null]) === JSON.stringify([r.locks, r.profile, r.max_rotation, r.caps ?? null]);

// What a plan changes against the model plan, in a few words.
function summarize(r: PlanScoreRequest, model: PlanScoreRequest, roster: GamePlayers): string {
  const name = (id: string) => lastName(roster.players.find((p) => p.player_id === id)?.name ?? id);
  const parts: string[] = [];
  for (const [id, lock] of Object.entries(r.locks)) if (model.locks[id] !== lock) parts.push(lock === "out" ? `${name(id)} out` : `${name(id)} starts`);
  for (const id of Object.keys(model.locks)) if (!r.locks[id]) parts.push(`${name(id)} free`);
  if (JSON.stringify(r.profile) !== JSON.stringify(model.profile)) parts.push(typeof r.profile === "string" ? r.profile : "custom weights");
  if (r.max_rotation !== model.max_rotation) parts.push(`at most ${r.max_rotation} players`);
  if (r.caps) parts.push("3-game caps");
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

function Hub({ gameId, oppCity, home, date, read, roster }: GameInfo & { read: GameRead; roster: GamePlayers }) {
  const { gamePlan, setGamePlan, startGame, liveGame, locksCleared, dismissLocksCleared } = useReplay();
  const navigate = useNavigate();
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
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!state) return null;

  const { draft, tried, current } = state;
  const shown = tried[current] ?? tried[0]!;
  const model = tried[0]!;
  const dirty = !sameRequest(draft, shown.score.request);
  const own = tried.filter((t) => t.own).length;
  const win = shown.score.win_probability;
  const live = liveGame?.game_id === gameId;
  const update = (f: (s: GamePlanState) => GamePlanState) => setGamePlan((g) => (g && g.gameId === gameId ? f(g) : g));
  const setDraft = (f: (d: PlanDraft) => PlanDraft) => update((s) => ({ ...s, draft: f(s.draft) }));

  const refresh = async () => {
    setBusy(true);
    setError(null);
    try {
      const request: PlanScoreRequest = { locks: draft.locks, profile: draft.profile, max_rotation: draft.max_rotation, ...(draft.caps ? { caps: draft.caps } : {}) };
      const score = await postPlanWinChance(MY_TEAM_ID, gameId, request);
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
  const play = () => {
    if (playBlocked) return;
    if (!live) startGame({ gameId, request: shown.score.request, label: shown.label, win_probability: win });
    navigate("/game");
  };
  const playBlocked = live ? null : dirty ? "Refresh the win chance first: Play uses the plan shown." : !shown.score.result.plan ? "This plan has no lineup to play." : null;

  const needs = [...new Set(read.reasons.map((r) => r.need))];
  const order = [...tried.keys()].sort((a, b) => Number(tried[b]!.own) - Number(tried[a]!.own) || (tried[a]!.own ? b - a : a - b));
  return (
    <>
      <section className="answer">
        <div>
          <h1 tabIndex={-1} id="page-title">
            Boston {home ? "vs" : "at"} {oppCity}:{" "}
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
            <span className="dim">({shown.label})</span>
          </h1>
          <p className="sub">
            {day(date)}, {home ? "home" : "away"}. The models say:{" "}
            <Src k="needs">{needs.length ? `play for ${needs.map((n) => NEED_LABEL[n]).join(" and ")}` : "no clear edge, play balanced"}</Src>. Change the rotation or the strategy, refresh the win
            chance, then play.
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
      {live && (
        <div className="notice" role="status">
          The {oppCity} game is in progress with {shown.label}.
          <Link className="btn small primary" to="/game">
            Resume the game
          </Link>
        </div>
      )}

      <div className="hub">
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
              ["horizon", "Next games"],
            ]}
          />
          <TabPanel id="hub" value={tab}>
            {tab === "matchup" && <Matchup read={read} oppCity={oppCity} />}
            {tab === "rotation" && (
              <div className="hub-rotation">
                <section className="board" aria-labelledby="five-h">
                  <header>
                    <h2 id="five-h">
                      <Term k="startingFive">Starting five</Term>
                    </h2>
                    <span className="note">
                      <Src k="plan">{shown.label}</Src>
                    </span>
                  </header>
                  <div className={dirty ? "stale" : undefined}>
                    <StartingFive score={shown.score} roster={roster} />
                  </div>
                  {dirty && <p className="note-stale">Out of date: refresh to see the new starting five.</p>}
                  {shown.score.result.notice && <p className="notice" style={{ marginTop: 8 }}>{shown.score.result.notice}</p>}
                </section>
                <section className="board" aria-labelledby="rot-h">
                  <header>
                    <h2 id="rot-h">Rotation</h2>
                    <span className="note">
                      <Term k="lock">Lock</Term> players, then refresh
                    </span>
                  </header>
                  <label className="slider-row">
                    <span>Most players in the rotation</span>
                    <input
                      type="range"
                      min={read.smallest_rotation ?? 5}
                      max={12}
                      value={draft.max_rotation}
                      aria-valuetext={`${draft.max_rotation} players`}
                      onChange={(e) => setDraft((d) => ({ ...d, max_rotation: Number(e.target.value) }))}
                    />
                    <b className="num">{draft.max_rotation}</b>
                  </label>
                  <p className="faint" style={{ fontSize: 12, margin: "-6px 0 10px" }}>
                    From {read.smallest_rotation ?? 5}: fewer players cannot fill 240 minutes inside their minute caps.
                    {draft.caps && (
                      <>
                        {" "}
                        Minute caps from the 3-game plan apply.{" "}
                        <button className="linklike" onClick={() => setDraft((d) => ({ ...d, caps: null }))}>
                          Remove them
                        </button>
                      </>
                    )}
                  </p>
                  <MinutesTable result={shown.score.result} locks={draft.locks} setLock={setLock} roster={roster} />
                </section>
              </div>
            )}
            {tab === "strategy" && (
              <div className="hub-strategy">
                <Priorities
                  key={`${current}-${tried.length}`}
                  profile={draft.profile}
                  initialPairs={draft.pairs}
                  setProfile={(profile, pairs) => setDraft((d) => ({ ...d, profile, pairs }))}
                />
                <section className="board">
                  <header>
                    <h2>Why the model plan uses these weights</h2>
                  </header>
                  <Reasons read={read} />
                </section>
              </div>
            )}
            {tab === "subs" && <PlanSubs gameId={gameId} request={shown.score.request} result={shown.score.result} roster={roster} />}
            {tab === "horizon" && (
              <PlanHorizon
                gameId={gameId}
                request={shown.score.request}
                planLabel={shown.label}
                onUseCaps={(caps) => {
                  setDraft((d) => ({ ...d, caps }));
                  setTab("rotation");
                }}
              />
            )}
          </TabPanel>
        </div>

        <aside className="board hub-side" aria-labelledby="gp-h">
          <header>
            <h2 id="gp-h">Game plan</h2>
          </header>
          {win === null ? (
            <p className="dim">No win chance: this plan has no lineup.</p>
          ) : (
            <WinBar p={win} us="Boston" them={oppCity} src="winPlan" />
          )}
          <p className="faint" style={{ fontSize: 13, margin: "8px 0 12px" }}>
            Win model{" "}
            <Src k="win">
              <span className="num">{pct(read.win.win_probability)}</span>
            </Src>
            , plan fit to the matchup{" "}
            <Src k="winPlan" extra={`Lever: ${read.plan_edge} log odds per 100% more matchup value.`}>
              <span className="num">{signed(shown.score.fit * 100)}%</span>
            </Src>
            .
          </p>
          {dirty && (
            <div className="notice" role="status" style={{ marginBottom: 10 }}>
              You changed the plan. Refresh to see its win chance.
            </div>
          )}
          {error && (
            <div className="notice" role="alert" style={{ marginBottom: 10 }}>
              {error}
            </div>
          )}
          <button className={`btn ${dirty ? "primary" : ""}`} style={{ width: "100%" }} onClick={refresh} aria-disabled={!dirty || busy} disabled={busy} title={!dirty ? "Change the plan first" : undefined}>
            {busy ? "Planning" : "Refresh win %"}
          </button>
          {!dirty && !busy && <p className="faint" style={{ fontSize: 12, marginTop: 4 }}>Change the rotation or the strategy to try another plan.</p>}
          <h3 className="dim" style={{ fontSize: 13, margin: "16px 0 8px" }}>
            Plans tried
          </h3>
          <ul className="tried">
            {order.map((i) => {
              const t = tried[i]!;
              const same = !t.own && i > 0 && t.score.win_probability === model.score.win_probability && JSON.stringify(t.score.result.plan?.minutes) === JSON.stringify(model.score.result.plan?.minutes);
              return (
                <li key={i}>
                  <button aria-pressed={i === current} onClick={() => load(i)}>
                    <span>{t.label}</span>
                    <b className="num">{t.score.win_probability === null ? "-" : pct(t.score.win_probability, 1)}</b>
                    <span className="sub">
                      {t.score.result.plan ? `${t.score.result.plan.minutes.length} players, ${same ? "same plan as the model plan" : t.summary}` : (t.score.result.lock_error ?? "No plan")}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
          <button className="btn primary play" onClick={play} aria-disabled={!!playBlocked} aria-describedby={playBlocked ? "play-why" : undefined}>
            {live ? "Resume the game" : `Play ${home ? "vs" : "at"} ${oppCity}`}
          </button>
          {playBlocked && (
            <p id="play-why" className="faint" style={{ fontSize: 12, marginTop: 6 }}>
              {playBlocked}
            </p>
          )}
        </aside>
      </div>
    </>
  );
}

function StartingFive({ score, roster }: { score: PlanScore; roster: GamePlayers }) {
  const plan = score.result.plan;
  if (!plan) return <Empty title="No plan">{score.result.lock_error}</Empty>;
  const names = new Map(roster.players.map((p) => [p.player_id, p]));
  return (
    <Court
      label={`Starting five: ${plan.starters.map((s) => `${names.get(s.player_id)?.name ?? s.player_id} as ${s.slot}`).join(", ")}`}
      starters={plan.starters.map((s) => ({
        name: names.get(s.player_id)?.name ?? s.player_id,
        slot: s.slot,
        position: names.get(s.player_id)?.position ?? "",
        minutes: plan.minutes.find((m) => m.player_id === s.player_id)?.minutes ?? 0,
      }))}
    />
  );
}

function Reasons({ read }: { read: GameRead }) {
  return (
    <>
      {read.reasons.length ? (
        <ul style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 10 }}>
          {read.reasons.map((x) => (
            <li key={x.title}>
              <Src k="needs">
                <b>{x.title}</b>
              </Src>{" "}
              <span className="badge info">more {NEED_LABEL[x.need]}</span>
              <div className="dim" style={{ fontSize: 14 }}>
                {x.detail}
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="dim">No clear matchup edge in the predictions, so every stat counts the same.</p>
      )}
      <div className="weights" style={{ marginTop: 16 }} aria-label="Matchup weights">
        {(["points", "rebounds", "assists"] as const).map((k) => (
          <div key={k}>
            <span style={{ textTransform: "capitalize" }}>{k}</span>
            <span className="track">
              <span style={{ width: `${read.priorities.weights[k] * 100}%` }} />
            </span>
            <span className="num r">
              <Src k="ahp">{read.priorities.weights[k].toFixed(2)}</Src>
            </span>
          </div>
        ))}
      </div>
      <p className="faint" style={{ fontSize: 13, marginTop: 8 }}>
        Each need sets the <Term k="ahp">AHP</Term> pair judgments, AHP turns them into the weights. <Term k="cr">Consistency ratio</Term>{" "}
        <Src k="ahp">{read.priorities.cr.toFixed(3)}</Src>.
      </p>
    </>
  );
}

// The scouting report: what the ML models predict, and what that means for the plan.
function Matchup({ read, oppCity }: { read: GameRead; oppCity: string }) {
  const line = read.team_line;
  const row = (team: string, l: { points: number; rebounds: number; assists: number }) => (
    <tr>
      <td>{team}</td>
      <td className="r num">{l.points.toFixed(1)}</td>
      <td className="r num">{l.rebounds.toFixed(1)}</td>
      <td className="r num">{l.assists.toFixed(1)}</td>
    </tr>
  );
  return (
    <div className="hub-matchup">
      <section className="board" aria-labelledby="pred-h">
        <header>
          <h2 id="pred-h">Scouting report</h2>
          <span className="note">
            <Term k="aautia">From the predictions</Term>
          </span>
        </header>
        <div style={{ display: "grid", gap: 16 }}>
          <div>
            <p className="dim" style={{ fontSize: 13, marginBottom: 6 }}>
              <Term k="winChance">Game result model</Term>, before any plan
            </p>
            <WinBar p={read.win.win_probability} us="Boston" them={oppCity} />
          </div>
          <DriverBars drivers={read.win.drivers} />
          <div>
            <p className="dim" style={{ fontSize: 13, marginBottom: 6 }}>
              <Term k="plays">Availability model</Term>
            </p>
            <p style={{ fontSize: 14 }}>
              <Src k="availability">{read.availability.likely} players</Src> likely to play.
              {read.availability.out.length > 0 && <span className="dim"> Unlikely: {read.availability.out.map(lastName).join(", ")}.</span>}
            </p>
          </div>
          <div>
            <p className="dim" style={{ fontSize: 13, marginBottom: 6 }}>
              <Src k="teamLine">Expected team line</Src>, per 240 minutes
            </p>
            <table className="table">
              <thead>
                <tr>
                  <th />
                  <th className="r">Points</th>
                  <th className="r">Rebounds</th>
                  <th className="r">Assists</th>
                </tr>
              </thead>
              <tbody>
                {row("Boston", line.us)}
                {line.them && row(oppCity, line.them)}
              </tbody>
            </table>
            <p className="faint" style={{ fontSize: 13, marginTop: 6 }}>
              {line.them
                ? `Production only. The win chance also reads the margin ratings, rest and home court, which is why it can favour the team with the smaller line.`
                : "Opponent players are in the prototype data for the Miami game only."}
            </p>
          </div>
          <Link to="/predict" className="dim" style={{ fontSize: 13 }}>
            Every player prediction
          </Link>
        </div>
      </section>
      <section className="board" aria-labelledby="needs-h">
        <header>
          <h2 id="needs-h">What this game needs</h2>
          <span className="note">
            <Term k="plntdia">Feeds the planner</Term>
          </span>
        </header>
        <Reasons read={read} />
      </section>
    </div>
  );
}
