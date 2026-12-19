import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { MY_TEAM_ID, getGamePlayers, getPlayByPlay, postSubstitutions, type PlanScoreRequest, type PlayByPlay, type PlayEvent } from "../api";
import { Await, Empty, Segmented, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, lastName } from "../lib/format";
import { useReplay } from "../state/replay";

// The game, play by play, like the sim screen of a sports game: the real events of the game replayed
// on a clock, with the scoreboard, the shot chart, the feed, the lead and the lineups. Next to the real
// lineup it shows the one your plan puts on court in the same 4-minute block.
// The next game plays here once the coach presses Play in the game plan; the replay point moves at the
// final buzzer. An older game opens with ?game=.
export function GameView() {
  const { games, played, opponent, setPlayed, liveGame, nextGame, lastGame } = useReplay();
  const [params] = useSearchParams();
  const asked = params.get("game");
  const index = asked ? games.findIndex((g) => g.game_id === asked) : liveGame ? played : -1;
  const game = games[index];
  if (!asked && !liveGame) {
    const opp = nextGame ? opponent(nextGame.opponent_id) : null;
    return (
      <div className="page">
        <h1 className="sr-only">Game</h1>
        <Empty
          title={nextGame && opp ? `Next: ${nextGame.home ? "vs" : "at"} ${opp.city}, ${day(nextGame.date)}` : "The season is over"}
          action={
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              {nextGame && (
                <Link className="btn primary" to="/plan">
                  Open the game plan
                </Link>
              )}
              {lastGame && (
                <Link className="btn" to={`/game?game=${lastGame.game_id}`}>
                  Replay the last game ({lastGame.home ? "vs" : "at"} {opponent(lastGame.opponent_id).city})
                </Link>
              )}
            </div>
          }
        >
          {nextGame ? "Play it from the game plan: the Play button is in the Game plan panel." : "Replay any played game from Review or Season."}
        </Empty>
      </div>
    );
  }
  if (!game) {
    return (
      <div className="page">
        <Empty title="No game to show" action={<Link className="btn" to="/plan">Open the game plan</Link>}>
          This game is not in the Boston season.
        </Empty>
      </div>
    );
  }
  const isLive = liveGame?.game_id === game.game_id;
  if (index >= played && !isLive) {
    return (
      <div className="page">
        <Empty title="This game is after the replay point" action={<button className="btn primary" onClick={() => setPlayed(index + 1)}>Play up to {day(game.date)}</button>}>
          Its events stay hidden until you move the replay point past it.
        </Empty>
      </div>
    );
  }
  const opp = opponent(game.opponent_id);
  return <GameLoader key={game.game_id} gameId={game.game_id} oppAbbr={opp.abbr} oppName={`${opp.city} ${opp.name}`} oppCity={opp.city} home={game.home} date={game.date} live={isLive} />;
}

type Info = { gameId: string; oppAbbr: string; oppName: string; oppCity: string; home: boolean; date: string; live: boolean };

function GameLoader(props: Info) {
  const pbp = useResource(() => getPlayByPlay(MY_TEAM_ID, props.gameId), [props.gameId]);
  const roster = useResource(() => getGamePlayers(MY_TEAM_ID, props.gameId), [props.gameId]);
  const names = useMemo(() => Object.fromEntries((roster.data?.players ?? []).map((p) => [p.player_id, p.name])), [roster.data]);
  return (
    <div className="page">
      <Await r={pbp} what="the play-by-play" isEmpty={(d) => d.events.length === 0}>
        {(d) => <Sim {...props} pbp={{ ...d, names: { ...names, ...d.names } }} />}
      </Await>
    </div>
  );
}

const SPEEDS = { "10": "10x", "30": "30x", "120": "120x" } as const;
type Speed = keyof typeof SPEEDS;
const TICK_MS = 100;

const clock = (left: number) => `${Math.floor(left / 60)}:${String(Math.floor(left % 60)).padStart(2, "0")}`;
const periodLabel = (p: number) => (p <= 4 ? `Q${p}` : p === 5 ? "OT" : `${p - 4}OT`);

// Who is on court at a time: the lineup at the start of the period, then its substitutions.
function onCourt(pbp: PlayByPlay, shown: PlayEvent[], side: "us" | "them") {
  const period = shown.length ? shown[shown.length - 1]!.period : 1;
  const start = pbp.periods.find((p) => p.period === period);
  const court = new Set(start?.[side] ?? []);
  for (const e of shown) {
    if (e.period !== period || e.side !== side) continue;
    if (e.kind === "sub_out") court.delete(e.person_id);
    if (e.kind === "sub_in") court.add(e.person_id);
  }
  return [...court];
}

// Running totals in the descriptions: "(12 PTS)" and "(Off:1 Def:4)".
function boxScore(shown: PlayEvent[]) {
  const box = new Map<string, { points: number; rebounds: number }>();
  for (const e of shown) {
    if (e.side !== "us" || !e.person_id) continue;
    const row = box.get(e.person_id) ?? { points: 0, rebounds: 0 };
    const pts = /\((\d+) PTS\)/.exec(e.description);
    if (pts) row.points = Number(pts[1]);
    const reb = /\(Off:(\d+) Def:(\d+)\)/.exec(e.description);
    if (reb && e.kind === "rebound") row.rebounds = Number(reb[1]) + Number(reb[2]);
    box.set(e.person_id, row);
  }
  return box;
}

const reducedMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
const pointsIn = (events: PlayEvent[], period: number) => {
  const inP = events.filter((e) => e.period === period);
  const before = events.filter((e) => e.period < period);
  const last = inP[inP.length - 1];
  const prev = before[before.length - 1];
  return last ? { us: last.score_us - (prev?.score_us ?? 0), them: last.score_them - (prev?.score_them ?? 0) } : null;
};

function Sim({ gameId, oppAbbr, oppName, oppCity, home, date, pbp, live }: Info & { pbp: PlayByPlay }) {
  const { playedPlan, finishGame } = useReplay();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const mine = playedPlan?.gameId === gameId ? playedPlan : null;
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(() => !reducedMotion());
  const [speed, setSpeed] = useState<Speed>("30");
  const done = t >= pbp.length;
  const [announce, setAnnounce] = useState("");

  useEffect(() => {
    if (!playing || done) return;
    const id = window.setInterval(() => setT((x) => Math.min(pbp.length, x + (Number(speed) * TICK_MS) / 1000)), TICK_MS);
    return () => window.clearInterval(id);
  }, [playing, speed, done, pbp.length]);
  // The final buzzer of the game being played moves the replay point past it.
  useEffect(() => {
    if (!done || !live) return;
    // Pin the URL to this game first, so the final score stays on screen once the replay point moves.
    if (params.get("game") !== gameId) navigate(`/game?game=${gameId}`, { replace: true });
    else finishGame();
  }, [done, live, finishGame, navigate, gameId, params]);

  const shown = useMemo(() => pbp.events.filter((e) => e.elapsed <= t), [pbp.events, t]);
  const last = shown[shown.length - 1];
  const score = { us: last?.score_us ?? 0, them: last?.score_them ?? 0 };
  const period = last?.period ?? 1;
  const left = last ? Math.max(0, (period <= 4 ? 720 : 300) - (t - (period <= 4 ? (period - 1) * 720 : 2880 + (period - 5) * 300))) : 720;
  const periods = pbp.periods.map((p) => p.period);
  // Say the score at the end of each period, for screen readers.
  const lastPeriod = useRef(1);
  useEffect(() => {
    if (period !== lastPeriod.current || done) {
      setAnnounce(`${done ? "Final" : `End of ${periodLabel(lastPeriod.current)}`}: Boston ${score.us}, ${oppCity} ${score.them}.`);
      lastPeriod.current = period;
    }
  }, [period, done, score.us, score.them, oppCity]);

  // The plan the game was played with (or the balanced plan for an older game), as the MDP substitution order.
  const request: PlanScoreRequest = mine?.request ?? { locks: {}, profile: "balanced", max_rotation: 12 };
  const subs = useResource(
    () => postSubstitutions(MY_TEAM_ID, gameId, { locks: request.locks, profile: request.profile, rho: 0.04, availability_threshold: 0.5, max_rotation: request.max_rotation, caps: request.caps }),
    [gameId, JSON.stringify(request)],
  );
  const block = Math.min(11, Math.floor(Math.min(t, 2879) / 240));
  const noPlan = !!subs.data && !subs.data.paths.length;
  const planned = period <= 4 ? (subs.data?.paths.find((p) => p.context === "balanced")?.lineups[block] ?? null) : null;
  const ours = onCourt(pbp, shown, "us");
  const theirs = onCourt(pbp, shown, "them");
  const name = (id: string) => lastName(pbp.names[id] ?? id);
  const nextPlay = pbp.events.find((e) => e.elapsed > t);
  const planLabel = mine ? mine.label : "Balanced plan";

  return (
    <>
      <h1 className="sr-only" id="page-title" tabIndex={-1}>
        Boston {home ? "vs" : "at"} {oppCity}, {live ? "live" : "replay"}
      </h1>
      <p className="sr-only" aria-live="polite">
        {announce}
      </p>
      <section className="scoreboard" aria-label="Scoreboard">
        <div className="team us">
          <span className="abbr">BOS</span>
          <b className="num">{score.us}</b>
        </div>
        <div className="mid">
          <span className="period">{done ? "Final" : periodLabel(period)}</span>
          <span className="num clock">{done ? (pbp.periods.length > 4 ? periodLabel(pbp.periods.length) : "") : clock(left)}</span>
          {!playing && !done && <span className="badge info">Paused</span>}
          <table className="linescore" aria-label="Points by period">
            <thead>
              <tr>
                <th />
                {periods.map((p) => (
                  <th key={p}>{periodLabel(p)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(["us", "them"] as const).map((side) => (
                <tr key={side}>
                  <th>{side === "us" ? "BOS" : oppAbbr}</th>
                  {periods.map((p) => {
                    const pts = p <= period ? pointsIn(shown, p) : null;
                    return <td key={p}>{pts ? pts[side] : ""}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          <span className="faint" style={{ fontSize: 12 }}>
            {home ? "Home" : "Away"}, {day(date)}. {live ? "Live: " : ""}
            {mine ? (
              <>
                {planLabel}
                {mine.win_probability !== null && (
                  <>
                    , <Src k="winPlan">{Math.round(mine.win_probability * 100)}%</Src> to win
                  </>
                )}
              </>
            ) : (
              <span className="badge">No plan played: showing the balanced plan</span>
            )}
          </span>
        </div>
        <div className="team them">
          <b className="num">{score.them}</b>
          <span className="abbr">{oppAbbr}</span>
        </div>
      </section>

      <div className="sim-controls" role="group" aria-label="Playback">
        <button className="btn primary small" onClick={() => (done ? (setT(0), setPlaying(true)) : setPlaying(!playing))}>
          {done ? "Replay" : playing ? "Pause" : "Play"}
        </button>
        <button className="btn small" disabled={!nextPlay} onClick={() => nextPlay && (setPlaying(false), setT(nextPlay.elapsed))}>
          Next play
        </button>
        <input
          type="range"
          min={0}
          max={pbp.length}
          value={t}
          aria-label="Game time"
          aria-valuetext={done ? "Final" : `${periodLabel(period)} ${clock(left)}`}
          onChange={(e) => {
            setPlaying(false);
            setT(Number(e.target.value));
          }}
          style={{ flex: 1 }}
        />
        <Segmented small label="Speed" value={speed} onChange={setSpeed} options={(Object.keys(SPEEDS) as Speed[]).map((s) => ({ value: s, label: SPEEDS[s] }))} />
        <button className="btn small" onClick={() => setT(pbp.length)} disabled={done}>
          Skip to the end
        </button>
        <Link className={`btn small${done ? " primary" : ""}`} to={`/review?game=${gameId}`} aria-disabled={!done && live} onClick={(e) => !done && live && e.preventDefault()}>
          {done ? "Review the game" : live ? "Review after the final" : "Review the game"}
        </Link>
      </div>

      <div className="sim-grid">
        <section className="board" aria-labelledby="shots-h">
          <header>
            <h2 id="shots-h">Shot chart</h2>
            <span className="note">
              <span className="mint">Boston</span> against <span className="ball">{oppName}</span>. Filled is made.
            </span>
          </header>
          <ShotChart shown={shown} />
          <Lead pbp={pbp} shown={shown} t={t} />
        </section>

        <section className="board" aria-labelledby="feed-h">
          <header>
            <h2 id="feed-h">Play by play</h2>
            <span className="note">The real events of the game</span>
          </header>
          <ol className="feed" aria-live="off">
            {shown
              .filter((e) => e.kind !== "period" || e.description.includes("Start"))
              .slice(-40)
              .reverse()
              .map((e, i) => (
                <li key={`${e.elapsed}-${i}`} className={e.side ?? "none"}>
                  <span className="num faint">
                    {periodLabel(e.period)} {clock(e.seconds_left)}
                  </span>
                  <span>{e.description}</span>
                  <span className="num">
                    {e.score_us}-{e.score_them}
                  </span>
                </li>
              ))}
          </ol>
        </section>

        <div style={{ display: "grid", gap: 16 }}>
          <section className="board" aria-labelledby="court-h">
            <header>
              <h2 id="court-h">On court</h2>
              <span className="note">{period <= 4 ? `Block ${block + 1} of 12` : "Overtime"}</span>
            </header>
            <table className="table">
              <thead>
                <tr>
                  <th>Boston, real</th>
                  <th>
                    <Src k="mdp" extra="The lineup your plan's substitution order puts on court in this 4-minute block.">
                      {mine ? "Your plan" : "Balanced plan"}
                    </Src>
                  </th>
                  <th>{oppAbbr}</th>
                </tr>
              </thead>
              <tbody>
                {Array.from({ length: 5 }, (_, i) => {
                  const real = ours[i];
                  const plan = planned?.[i];
                  return (
                    <tr key={i}>
                      <td className={real && planned && !planned.includes(real) ? "ball" : undefined}>{real ? name(real) : "?"}</td>
                      <td className={plan && !ours.includes(plan) ? "faint" : undefined}>{plan ? name(plan) : "-"}</td>
                      <td>{theirs[i] ? name(theirs[i]!) : "?"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <p className="faint" style={{ fontSize: 12, marginTop: 6 }}>
              {noPlan
                ? "Your plan has no lineup, so there is nothing to compare."
                : planned
                  ? `${ours.filter((id) => planned.includes(id)).length} of 5 match your plan. Orange: on court, not in your plan. Grey: in your plan, on the bench.`
                  : period > 4
                    ? "Overtime: your plan covers the 48 minutes of regulation."
                    : "Loading your plan."}
              {(ours.length !== 5 || theirs.length !== 5) && " A question mark is a player the data does not show: he did nothing recorded in this period yet."}
            </p>
          </section>
          <section className="board" aria-labelledby="box-h">
            <header>
              <h2 id="box-h">Boston box</h2>
            </header>
            <LiveBox shown={shown} name={name} onCourt={ours} />
          </section>
        </div>
      </div>
    </>
  );
}

// Half court seen from above, basket at the bottom. Units are the legacy tenths of feet from the basket.
function ShotChart({ shown }: { shown: PlayEvent[] }) {
  const shots = shown.filter((e) => e.shot);
  const lastShot = shots[shots.length - 1];
  const Y = (y: number) => 417.5 - y;
  return (
    <svg viewBox="-250 0 500 470" className="shot-chart" role="img" aria-label={`${shots.length} shots so far`}>
      <g className="lines">
        <rect x={-250} y={0} width={500} height={470} />
        <rect x={-80} y={280} width={160} height={190} />
        <circle cx={0} cy={280} r={60} />
        <path d={`M -220 470 L -220 ${Y(89.5)} A 237.5 237.5 0 0 1 220 ${Y(89.5)} L 220 470`} />
        <path d={`M -40 ${Y(0)} A 40 40 0 0 1 40 ${Y(0)}`} />
        <path d="M -60 0 A 60 60 0 0 0 60 0" />
        <circle cx={0} cy={Y(0)} r={7.5} />
        <line x1={-30} y1={Y(-7.5)} x2={30} y2={Y(-7.5)} />
      </g>
      {shots.map((e, i) => (
        <circle
          key={i}
          cx={e.shot!.x}
          cy={Y(e.shot!.y)}
          r={e === lastShot ? 9 : 6}
          className={`shot ${e.side ?? ""} ${e.shot!.made ? "made" : "missed"}${e === lastShot ? " last" : ""}`}
        >
          <title>{e.description}</title>
        </circle>
      ))}
    </svg>
  );
}

// The Boston lead over the game time, with the quarter lines.
function Lead({ pbp, shown, t }: { pbp: PlayByPlay; shown: PlayEvent[]; t: number }) {
  const W = 500;
  const H = 90;
  const scoring = pbp.events.filter((e, i, all) => i === 0 || e.score_us !== all[i - 1]!.score_us || e.score_them !== all[i - 1]!.score_them);
  const maxLead = Math.max(10, ...scoring.map((e) => Math.abs(e.score_us - e.score_them)));
  const x = (s: number) => (s / pbp.length) * W;
  const y = (lead: number) => H / 2 - (lead / maxLead) * (H / 2 - 4);
  let d = `M 0 ${y(0)}`;
  let lead = 0;
  for (const e of shown) {
    if (e.score_us - e.score_them === lead) continue;
    d += ` H ${x(e.elapsed)} V ${y(e.score_us - e.score_them)}`;
    lead = e.score_us - e.score_them;
  }
  d += ` H ${x(t)}`;
  const quarters = pbp.periods.slice(1).map((p) => (p.period <= 4 ? (p.period - 1) * 720 : 2880 + (p.period - 5) * 300));
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="lead-chart" role="img" aria-label={`Boston lead ${lead >= 0 ? "+" : ""}${lead}`}>
      <line x1={0} x2={W} y1={y(0)} y2={y(0)} className="zero" />
      {quarters.map((q) => (
        <line key={q} x1={x(q)} x2={x(q)} y1={0} y2={H} className="q" />
      ))}
      <path d={d} className="lead" />
      <text x={4} y={12} className="lbl">
        Boston ahead
      </text>
      <text x={4} y={H - 4} className="lbl">
        Boston behind
      </text>
      {shown.length > 0 && (
        <text x={W - 4} y={12} textAnchor="end" className="lbl now">
          {lead > 0 ? `+${lead}` : lead}
        </text>
      )}
    </svg>
  );
}

function LiveBox({ shown, name, onCourt }: { shown: PlayEvent[]; name: (id: string) => string; onCourt: string[] }) {
  const box = boxScore(shown);
  const rows = [...box].filter(([, r]) => r.points || r.rebounds).sort((a, b) => b[1].points - a[1].points);
  if (!rows.length) return <p className="dim">No points yet.</p>;
  return (
    <div className="scroll" style={{ maxHeight: 220 }}>
      <table className="table">
        <thead>
          <tr>
            <th>Player</th>
            <th className="r">PTS</th>
            <th className="r">REB</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([id, r]) => (
            <tr key={id}>
              <td>
                {name(id)} {onCourt.includes(id) && <span className="mint" aria-label="on court">●</span>}
              </td>
              <td className="r num">{r.points}</td>
              <td className="r num">{r.rebounds}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
