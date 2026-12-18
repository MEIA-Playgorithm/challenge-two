import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { MY_TEAM_ID, SEASON, getGamePlayers, getPlayerHistory, type PlayerGame, type PlayerHistory } from "../api";
import { PlayerAvatar, TeamLogo, headshotUrl } from "../components/Media";
import { Await, Empty, Segmented, StatusBadge } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { addDaysIso, day, f1, pct, signed } from "../lib/format";
import { useReplay } from "../state/replay";

type Metric = "minutes" | "points" | "rebounds" | "assists";
const METRICS: { id: Metric; label: string; short: string }[] = [
  { id: "minutes", label: "Minutes", short: "MIN" },
  { id: "points", label: "Points", short: "PTS" },
  { id: "rebounds", label: "Rebounds", short: "REB" },
  { id: "assists", label: "Assists", short: "AST" },
];

const mean = (xs: number[]) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 0);
const seasonLabel = (start: number) => `${start}-${String((start + 1) % 100).padStart(2, "0")}`;

export function PlayerView() {
  const { playerId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const { nextGame, games } = useReplay();
  const before = nextGame?.date ?? addDaysIso(games[games.length - 1]?.date ?? "2026-04-13", 1);
  const picked = Number(params.get("season"));
  const season = Number.isInteger(picked) && picked > 1940 && picked < SEASON ? picked : SEASON;
  const r = useResource(() => getPlayerHistory(MY_TEAM_ID, playerId, before, season === SEASON ? undefined : season), [playerId, before, season]);
  const pick = (s: number) =>
    setParams((p) => {
      if (s === SEASON) p.delete("season");
      else p.set("season", String(s));
      return p;
    });
  return (
    <div className="page">
      <nav className="crumbs" aria-label="Breadcrumb">
        <Link className="crumb-back" to="/season?tab=roster" aria-label="Back to the roster">
          <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
            <path d="M10 3 5 8l5 5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </Link>
        <Link to="/season">Season</Link>
        <span className="crumb-sep" aria-hidden="true">/</span>
        <Link to="/season?tab=roster">Roster</Link>
        <span className="crumb-sep" aria-hidden="true">/</span>
        <span aria-current="page">{r.data?.name ?? "Player"}</span>
      </nav>
      <Await r={r} what="the player">
        {(d) => <Profile d={d} onSeason={pick} />}
      </Await>
    </div>
  );
}

function Profile({ d, onSeason }: { d: PlayerHistory; onSeason: (s: number) => void }) {
  const { nextGame, opponent } = useReplay();
  const current = d.season_start === SEASON;
  useEffect(() => {
    document.title = `${d.name} - Playgorithm`;
  }, [d.name]);
  const seasonRows = d.seasons.filter((s) => s.season_start === d.season_start);
  const choices = [SEASON, ...Array.from(new Set(d.seasons.map((s) => s.season_start))).sort((a, b) => b - a)];
  const played = d.games.filter((g) => g.played);
  const last = d.games[d.games.length - 1];
  const teamId = last?.team_id ?? seasonRows[seasonRows.length - 1]?.team_id ?? MY_TEAM_ID;
  const team = opponent(teamId);
  const avg = (k: Metric, gs = played) => mean(gs.map((g) => g[k]));
  const last5 = played.slice(-5);
  const todayReport = current && nextGame ? d.reports.find((x) => x.game_id === nextGame.game_id) : undefined;
  const missed = d.games.filter((g) => !g.played).length;

  return (
    <>
      <section className="answer player-hero" style={{ ["--team" as string]: TEAM_COLORS[teamId] ?? "#2ef2b3" }}>
        <HeroBackdrop id={d.player_id} />
        <PlayerAvatar id={d.player_id} size={104} label={d.name} />
        <div className="hero-text">
          <h1>{d.name}</h1>
          <p className="sub with-media">
            <TeamLogo id={teamId} size={20} /> {team.city} {team.name}
            <span className="faint">·</span> {d.position ?? "n/a"}
            {d.age !== null && (
              <>
                <span className="faint">·</span> {d.age} years
              </>
            )}
            {todayReport && <StatusBadge status={todayReport.status} availability={todayReport.status === "Out" ? 0 : 1} />}
          </p>
        </div>
        <div className="aside">
          <SeasonPicker value={d.season_start} choices={choices} seasons={d.seasons} onChange={onSeason} />
        </div>
      </section>

      <section className="board">
        <header>
          <h2>Season {seasonLabel(d.season_start)}</h2>
          <span className="note with-media">
            {current ? `Before ${day(d.before)}.` : "Regular season"}
            {!current &&
              seasonRows.map((s, i) => (
                <span key={s.team_id} className="with-media">
                  {i === 0 ? "with" : "and"} {s.team_id && <TeamLogo id={s.team_id} size={16} />}
                  {s.team_id ? opponent(s.team_id).abbr : "n/a"}
                </span>
              ))}
            {!current && "."} Averages of the games he played.
          </span>
          {!current && (
            <div className="right">
              <button className="btn small" onClick={() => onSeason(SEASON)}>
                Back to {seasonLabel(SEASON)}
              </button>
            </div>
          )}
        </header>
        {played.length === 0 ? (
          <Empty title="No minutes">{current ? "He has not played a game before the replay point." : "There is no game of his in this season in the data."}</Empty>
        ) : (
          <div className="stats">
            <div className="stat">
              <small>Games</small>
              <strong className="num">{played.length}</strong>
              <small>{played.filter((g) => g.start).length} starts{missed ? `, ${missed} without minutes` : ""}</small>
            </div>
            {METRICS.map((m) => {
              const all = avg(m.id);
              const recent = avg(m.id, last5);
              const diff = recent - all;
              return (
                <div className="stat" key={m.id}>
                  <small>{m.label}</small>
                  <strong className="num">{f1(all)}</strong>
                  <small className={Math.abs(diff) < 0.5 ? "faint" : diff > 0 ? "mint" : "red"}>
                    last 5: {f1(recent)} ({signed(Math.abs(diff) < 0.05 ? 0 : diff)})
                  </small>
                </div>
              );
            })}
          </div>
        )}
      </section>

      <div className="grid-2">
        <GameByGame games={d.games} />
        {!current ? (
          <SeasonCard d={d} />
        ) : nextGame && teamId === MY_TEAM_ID ? (
          <NextGame playerId={d.player_id} gameId={nextGame.game_id} />
        ) : (
          <section className="board">
            <header>
              <h2>Next game</h2>
            </header>
            <Empty title="No preview">{nextGame ? `He is not in the ${opponent(MY_TEAM_ID).name} squad at this replay point.` : "The season is over."}</Empty>
          </section>
        )}
      </div>

      <LastGames games={d.games} current={current} />

      <div className="grid-2">
        <Seasons d={d} onSeason={onSeason} />
        <Reports d={d} />
      </div>
    </>
  );
}

function GameByGame({ games }: { games: PlayerGame[] }) {
  const [metric, setMetric] = useState<Metric>("points");
  const { opponent } = useReplay();
  const label = METRICS.find((m) => m.id === metric)!.label;
  const W = 600;
  const H = 180;
  const pad = { l: 30, r: 8, t: 10, b: 22 };
  const values = games.map((g) => g[metric]);
  const playedValues = games.filter((g) => g.played).map((g) => g[metric]);
  const top = Math.max(4, ...values) * 1.1;
  const n = Math.max(1, games.length);
  const slot = (W - pad.l - pad.r) / n;
  const X = (i: number) => pad.l + i * slot;
  const Y = (v: number) => pad.t + (1 - v / top) * (H - pad.t - pad.b);
  const average = mean(playedValues);
  // Rolling mean of the last 5 games he played, drawn at each played game.
  const rolling: [number, number][] = [];
  const seen: number[] = [];
  games.forEach((g, i) => {
    if (!g.played) return;
    seen.push(g[metric]);
    rolling.push([X(i) + slot / 2, mean(seen.slice(-5))]);
  });
  const step = [1, 2, 5, 10, 20].find((s) => top / s <= 4) ?? 20;
  const ticks = Array.from({ length: Math.floor(top / step) + 1 }, (_, i) => i * step);

  return (
    <section className="board">
      <header>
        <h2>Game by game</h2>
        <div className="right">
          <Segmented label="Stat" value={metric} onChange={setMetric} small options={METRICS.map((m) => ({ value: m.id, label: m.short }))} />
        </div>
      </header>
      {games.length === 0 ? (
        <Empty title="No games yet">The chart fills in after his first game.</Empty>
      ) : (
        <>
          <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`${label} in each game of the season, average ${f1(average)}`}>
            {ticks.map((v) => (
              <g key={v}>
                <line x1={pad.l} x2={W - pad.r} y1={Y(v)} y2={Y(v)} stroke="var(--line)" />
                <text x={pad.l - 6} y={Y(v) + 4} textAnchor="end" fontSize="11" fill="var(--dim)">
                  {v}
                </text>
              </g>
            ))}
            {games.map((g, i) => {
              const opp = g.opponent_id ? opponent(g.opponent_id).abbr : "?";
              const title = `${day(g.date)} ${g.home ? "vs" : "at"} ${opp}: ${g.played ? `${g[metric]} ${label.toLowerCase()}` : "did not play"}`;
              return g.played ? (
                <rect
                  key={g.game_id}
                  x={X(i) + slot * 0.15}
                  width={Math.max(1, slot * 0.7)}
                  y={Y(g[metric])}
                  height={Math.max(1, Y(0) - Y(g[metric]))}
                  rx={1}
                  fill={g.team_id === MY_TEAM_ID ? "var(--mint)" : "var(--dim)"}
                  opacity={g.start ? 0.85 : 0.5}
                >
                  <title>{title}</title>
                </rect>
              ) : (
                <rect key={g.game_id} x={X(i) + slot * 0.15} width={Math.max(1, slot * 0.7)} y={Y(0) - 2} height={2} fill="var(--red)">
                  <title>{title}</title>
                </rect>
              );
            })}
            <line x1={pad.l} x2={W - pad.r} y1={Y(average)} y2={Y(average)} stroke="var(--chalk)" strokeDasharray="4 4" opacity={0.6} />
            {rolling.length > 1 && (
              <polyline fill="none" stroke="var(--ball)" strokeWidth="2" points={rolling.map(([x, v]) => `${x},${Y(v)}`).join(" ")} />
            )}
            <text x={pad.l} y={H - 6} fontSize="11" fill="var(--dim)">
              {day(games[0]!.date, false)}
            </text>
            <text x={W - pad.r} y={H - 6} textAnchor="end" fontSize="11" fill="var(--dim)">
              {day(games[games.length - 1]!.date, false)}
            </text>
          </svg>
          <div className="legend" style={{ marginTop: 6 }}>
            <span>
              <i className="swatch" style={{ background: "var(--mint)" }} /> Started
            </span>
            <span>
              <i className="swatch" style={{ background: "var(--mint)", opacity: 0.5 }} /> From the bench
            </span>
            <span>
              <i className="swatch" style={{ background: "var(--red)" }} /> No minutes
            </span>
            <span>
              <i className="swatch" style={{ background: "var(--ball)" }} /> Last 5 average
            </span>
            <span>
              <i className="swatch" style={{ border: "1px dashed var(--chalk)" }} /> Season average {f1(average)}
            </span>
          </div>
        </>
      )}
    </section>
  );
}

function NextGame({ playerId, gameId }: { playerId: string; gameId: string }) {
  const { nextGame, opponent } = useReplay();
  const r = useResource(() => getGamePlayers(MY_TEAM_ID, gameId), [gameId]);
  const opp = nextGame ? opponent(nextGame.opponent_id) : null;
  return (
    <section className="board">
      <header>
        <h2>Next game</h2>
        {nextGame && opp && (
          <span className="note with-media">
            {nextGame.home ? "vs" : "at"} <TeamLogo id={nextGame.opponent_id} size={18} /> {opp.name}, {day(nextGame.date)}
          </span>
        )}
      </header>
      <Await r={r} what="the preview" isEmpty={(d) => !d.players.some((p) => p.player_id === playerId)} empty={<Empty title="Not in the preview">He is not on the list of players for this game.</Empty>}>
        {(d) => {
          const p = d.players.find((x) => x.player_id === playerId)!;
          const m = p.minutes_prediction;
          return (
            <div className="next-preview">
              <div className="stats">
                <div className="stat">
                  <small>Chance to play</small>
                  <strong className={`num ${p.availability < 0.5 ? "red" : ""}`}>{pct(p.availability)}</strong>
                  <small>
                    {p.status ? (
                      <>
                        <StatusBadge status={p.status} availability={p.availability} /> {p.status_reason}
                      </>
                    ) : (
                      "Not on the injury report"
                    )}
                  </small>
                </div>
                <div className="stat">
                  <small>Expected minutes</small>
                  <strong className="num">{m ? f1(m.value) : "n/a"}</strong>
                  {m && <small className="faint">likely {f1(m.low)} to {f1(m.high)}</small>}
                </div>
              </div>
              {p.ranges && (
                <table className="table" style={{ marginTop: 14 }}>
                  <thead>
                    <tr>
                      <th>Expected</th>
                      <th className="r">Value</th>
                      <th className="r">Likely range</th>
                      <th className="r">Season avg</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(["points", "rebounds", "assists"] as const).map((k) => (
                      <tr key={k}>
                        <td style={{ textTransform: "capitalize" }}>{k}</td>
                        <td className="r num">
                          <b>{f1(p.ranges![k].value)}</b>
                        </td>
                        <td className="r num dim">
                          {f1(p.ranges![k].low)} to {f1(p.ranges![k].high)}
                        </td>
                        <td className="r num dim">{f1(p[k])}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              <div className="team-row" style={{ marginTop: 12 }}>
                <span>
                  Rest: <b className="num">{p.days_since_last_game === null ? "n/a" : `${p.days_since_last_game} day${p.days_since_last_game === 1 ? "" : "s"}`}</b>
                </span>
                <span>
                  Fatigue: <b className={`num ${p.fatigue >= 1 ? "red" : ""}`}>{f1(p.fatigue)}</b>
                </span>
                <span>
                  Form: <b className={`num ${p.form >= 1.05 ? "mint" : p.form <= 0.95 ? "red" : ""}`}>{f1(p.form)}</b>
                </span>
                {p.role && (
                  <span>
                    Role: <b>{p.role}</b>
                  </span>
                )}
              </div>
              <p style={{ marginTop: 12 }}>
                <Link className="btn" to="/plan">
                  Open the game plan
                </Link>
              </p>
            </div>
          );
        }}
      </Await>
    </section>
  );
}

function LastGames({ games, current }: { games: PlayerGame[]; current: boolean }) {
  const { opponent } = useReplay();
  const [all, setAll] = useState(false);
  const rows = games.slice().reverse().slice(0, all ? undefined : 10);
  if (!games.length) return null;
  return (
    <section className="board">
      <header>
        <h2>{current ? "Last games" : "Games"}</h2>
        <span className="note">
          Played {games.filter((g) => g.played).length} of {games.length} games on the team sheet
        </span>
        {games.length > 10 && (
          <div className="right">
            <button className="btn small" onClick={() => setAll((x) => !x)}>
              {all ? (current ? "Show the last 10" : "Show 10") : `Show all ${games.length}`}
            </button>
          </div>
        )}
      </header>
      <div className="scroll" tabIndex={0} role="region" aria-label="Last games">
        <table className="table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Opponent</th>
              <th>Result</th>
              <th>Role</th>
              <th className="r">Min</th>
              <th className="r">Pts</th>
              <th className="r">Reb</th>
              <th className="r">Ast</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((g) => {
              const won = g.team_score !== null && g.opponent_score !== null ? g.team_score > g.opponent_score : null;
              const opp = g.opponent_id ? opponent(g.opponent_id) : null;
              return (
                <tr key={g.game_id} className={g.played ? undefined : "muted"}>
                  <td className="num dim">{day(g.date)}</td>
                  <td>
                    <span className="with-media">
                      {g.home ? "vs" : "at"} {g.opponent_id && <TeamLogo id={g.opponent_id} size={18} />} {opp?.abbr ?? "n/a"}
                      {g.team_id !== MY_TEAM_ID && <span className="faint"> (with {opponent(g.team_id).abbr})</span>}
                    </span>
                  </td>
                  <td>
                    {won !== null && (
                      <span className="with-media">
                        <span className={`badge plain ${won ? "ok" : "bad"}`}>{won ? "W" : "L"}</span>
                        <span className="num dim">
                          {g.team_score}-{g.opponent_score}
                        </span>
                      </span>
                    )}
                  </td>
                  <td className="dim">{g.played ? (g.start ? "Starter" : "Bench") : "Did not play"}</td>
                  <td className="r num">{g.played ? f1(g.minutes) : "-"}</td>
                  <td className="r num">{g.played ? g.points : "-"}</td>
                  <td className="r num">{g.played ? g.rebounds : "-"}</td>
                  <td className="r num">{g.played ? g.assists : "-"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Seasons({ d, onSeason }: { d: PlayerHistory; onSeason: (s: number) => void }) {
  const { opponent } = useReplay();
  const rows = d.seasons.slice().reverse();
  return (
    <section className="board">
      <header>
        <h2>Earlier seasons</h2>
        <span className="note">Regular season, per game. Pick a season to see its games.</span>
      </header>
      {rows.length === 0 ? (
        <Empty title="First NBA season">There is no earlier season for him in the data.</Empty>
      ) : (
        <div className="scroll" tabIndex={0} role="region" aria-label="Earlier seasons">
          <table className="table">
            <thead>
              <tr>
                <th>Season</th>
                <th>Team</th>
                <th className="r">GP</th>
                <th className="r">Min</th>
                <th className="r">Pts</th>
                <th className="r">Reb</th>
                <th className="r">Ast</th>
                <th className="r">FG%</th>
                <th className="r">3P%</th>
                <th className="r">+/-</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((s) => (
                <tr key={`${s.season_start}-${s.team_id}`} className={s.season_start === d.season_start ? "picked" : undefined}>
                  <td className="num">
                    <button className="link-button" onClick={() => onSeason(s.season_start)} aria-pressed={s.season_start === d.season_start}>
                      {seasonLabel(s.season_start)}
                    </button>
                  </td>
                  <td>
                    <span className="with-media">
                      {s.team_id && <TeamLogo id={s.team_id} size={18} />} {s.team_id ? opponent(s.team_id).abbr : "n/a"}
                    </span>
                  </td>
                  <td className="r num">{s.games}</td>
                  <td className="r num">{f1(s.minutes)}</td>
                  <td className="r num">{f1(s.points)}</td>
                  <td className="r num">{f1(s.rebounds)}</td>
                  <td className="r num">{f1(s.assists)}</td>
                  <td className="r num dim">{s.fg_pct === null ? "-" : pct(s.fg_pct, 1)}</td>
                  <td className="r num dim">{s.three_pct === null ? "-" : pct(s.three_pct, 1)}</td>
                  <td className={`r num ${s.plus_minus > 0 ? "mint" : s.plus_minus < 0 ? "red" : "dim"}`}>{signed(s.plus_minus)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function Reports({ d }: { d: PlayerHistory }) {
  const [all, setAll] = useState(false);
  const out = d.reports.filter((x) => x.status === "Out").length;
  const rows = d.reports.slice().reverse().slice(0, all ? undefined : 8);
  const gameOf = new Map(d.games.map((g) => [g.game_id, g]));
  return (
    <section className="board">
      <header>
        <h2>Injury reports</h2>
        <span className="note">
          {seasonLabel(d.season_start)}: on {d.reports.length} report{d.reports.length === 1 ? "" : "s"}, out for {out}
        </span>
        {d.reports.length > 8 && (
          <div className="right">
            <button className="btn small" onClick={() => setAll((x) => !x)}>
              {all ? "Show fewer" : `Show all ${d.reports.length}`}
            </button>
          </div>
        )}
      </header>
      {rows.length === 0 ? (
        <Empty title="Never on the report">
          {d.season_start === SEASON ? "He was not on any injury report before the replay point." : "There is no injury report line of his for this season in the data."}
        </Empty>
      ) : (
        <table className="table">
          <tbody>
            {rows.map((x) => {
              const g = gameOf.get(x.game_id);
              return (
                <tr key={x.game_id}>
                  <td className="num dim">{day(x.date)}</td>
                  <td>
                    <StatusBadge status={x.status} availability={x.status === "Out" ? 0 : 1} />
                  </td>
                  <td className="dim">{x.reason.replace(/^Injury\/Illness - /, "")}</td>
                  <td className="r dim">{g?.played ? `played ${f1(g.minutes)} min` : x.date >= d.before ? <span className="faint">next game</span> : "did not play"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      <p className="faint" style={{ fontSize: 12, marginTop: 8 }}>
        A player can play after being listed as questionable.
      </p>
    </section>
  );
}

// For an earlier season, in place of the next game: the shooting and the +/- of the season, by team.
function SeasonCard({ d }: { d: PlayerHistory }) {
  const { opponent } = useReplay();
  const rows = d.seasons.filter((s) => s.season_start === d.season_start);
  const played = d.games.filter((g) => g.played);
  const decided = played.filter((g) => g.team_score !== null && g.opponent_score !== null);
  const wins = decided.filter((g) => g.team_score! > g.opponent_score!).length;
  return (
    <section className="board">
      <header>
        <h2>Season in numbers</h2>
        <span className="note">{seasonLabel(d.season_start)}, regular season</span>
      </header>
      {rows.length === 0 ? (
        <Empty title="No season totals">There is no total of his for this season in the data.</Empty>
      ) : (
        <>
          {rows.map((s) => (
            <div key={s.team_id} className="season-team">
              <div className="with-media season-team-name">
                {s.team_id && <TeamLogo id={s.team_id} size={28} />}
                <b>
                  {s.team_id ? `${opponent(s.team_id).city} ${opponent(s.team_id).name}` : "Team not in the data"}
                </b>
                <span className="faint">{s.games} games</span>
              </div>
              <div className="stats">
                <div className="stat">
                  <small>FG%</small>
                  <strong className="num">{s.fg_pct === null ? "-" : pct(s.fg_pct, 1)}</strong>
                </div>
                <div className="stat">
                  <small>3P%</small>
                  <strong className="num">{s.three_pct === null ? "-" : pct(s.three_pct, 1)}</strong>
                </div>
                <div className="stat">
                  <small>+/- per game</small>
                  <strong className={`num ${s.plus_minus > 0 ? "mint" : s.plus_minus < 0 ? "red" : ""}`}>{signed(s.plus_minus)}</strong>
                </div>
              </div>
            </div>
          ))}
          {decided.length > 0 && (
            <p className="dim" style={{ marginTop: 12, fontSize: 14 }}>
              His team went <b className="mint num">{wins}</b> wins and <b className="red num">{decided.length - wins}</b> losses in the games he played.
            </p>
          )}
        </>
      )}
    </section>
  );
}

// Main colour of each team, for the glow behind the player.
const TEAM_COLORS: Record<string, string> = {
  "1610612737": "#e03a3e", "1610612738": "#007a33", "1610612739": "#860038", "1610612740": "#0c2340",
  "1610612741": "#ce1141", "1610612742": "#00538c", "1610612743": "#0e2240", "1610612744": "#1d428a",
  "1610612745": "#ce1141", "1610612746": "#c8102e", "1610612747": "#552583", "1610612748": "#98002e",
  "1610612749": "#00471b", "1610612750": "#236192", "1610612751": "#777d84", "1610612752": "#006bb6",
  "1610612753": "#0077c0", "1610612754": "#fdbb30", "1610612755": "#006bb6", "1610612756": "#e56020",
  "1610612757": "#e03a3e", "1610612758": "#5a2d81", "1610612759": "#c4ced4", "1610612760": "#007ac1",
  "1610612761": "#ce1141", "1610612762": "#753bbd", "1610612763": "#5d76a9", "1610612764": "#e31837",
  "1610612765": "#c8102e", "1610612766": "#00788c",
};

// The headshot again behind the header, large, blurred, faded and slowly moving. Decorative, hidden when it fails.
// The CDN refuses the 1040x760 size to browsers (Access Denied), and the blur hides that 260x190 is small.
function HeroBackdrop({ id }: { id: string }) {
  const [failed, setFailed] = useState(false);
  return (
    <div className="hero-backdrop" aria-hidden="true">
      <div className="hero-glow" />
      {!failed && <img src={headshotUrl(id)} alt="" onError={() => setFailed(true)} />}
    </div>
  );
}

// A listbox for the season: each option shows the team logos and the games and points of that season.
function SeasonPicker({
  value,
  choices,
  seasons,
  onChange,
}: {
  value: number;
  choices: number[];
  seasons: PlayerHistory["seasons"];
  onChange: (s: number) => void;
}) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(Math.max(0, choices.indexOf(value)));
  const box = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const id = "season-picker";

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (!box.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    list.current?.focus();
    return () => document.removeEventListener("mousedown", close);
  }, [open]);
  useEffect(() => {
    list.current?.querySelector(`[data-i="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active, open]);

  const pick = (i: number) => {
    setOpen(false);
    const s = choices[i];
    if (s !== undefined && s !== value) onChange(s);
  };
  const onKey = (e: KeyboardEvent) => {
    const keys: Record<string, () => void> = {
      ArrowDown: () => setActive((i) => Math.min(choices.length - 1, i + 1)),
      ArrowUp: () => setActive((i) => Math.max(0, i - 1)),
      Home: () => setActive(0),
      End: () => setActive(choices.length - 1),
      Enter: () => pick(active),
      " ": () => pick(active),
      Escape: () => setOpen(false),
      Tab: () => setOpen(false),
    };
    const run = keys[e.key];
    if (!run) return;
    if (e.key !== "Tab") e.preventDefault();
    run();
  };

  return (
    <div className="season-pick" ref={box}>
      <span className="season-pick-label" id={`${id}-label`}>
        Season
      </span>
      <button
        type="button"
        className="season-pick-button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-labelledby={`${id}-label ${id}-value`}
        onClick={() => {
          setActive(Math.max(0, choices.indexOf(value)));
          setOpen((o) => !o);
        }}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            setActive(Math.max(0, choices.indexOf(value)));
            setOpen(true);
          }
        }}
      >
        <span id={`${id}-value`}>{seasonLabel(value)}</span>
        {value === SEASON && <span className="season-tag">Replay</span>}
        <svg className="season-chevron" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
          <path d="M3 5l4 4 4-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      {open && (
        <ul
          ref={list}
          className="season-menu"
          role="listbox"
          tabIndex={-1}
          aria-labelledby={`${id}-label`}
          aria-activedescendant={`${id}-opt-${active}`}
          onKeyDown={onKey}
        >
          {choices.map((s, i) => {
            const rows = seasons.filter((x) => x.season_start === s);
            const games = rows.reduce((a, x) => a + x.games, 0);
            const points = games ? rows.reduce((a, x) => a + x.points * x.games, 0) / games : null;
            return (
              <li
                key={s}
                id={`${id}-opt-${i}`}
                data-i={i}
                role="option"
                aria-selected={s === value}
                className={`season-option${i === active ? " active" : ""}`}
                onMouseEnter={() => setActive(i)}
                onClick={() => pick(i)}
              >
                <span className="season-option-year num">{seasonLabel(s)}</span>
                <span className="season-option-teams">
                  {rows.map((x) => (x.team_id ? <TeamLogo key={x.team_id} id={x.team_id} size={18} /> : null))}
                </span>
                <span className="season-option-meta">
                  {s === SEASON ? (
                    <span className="season-tag">Replay</span>
                  ) : (
                    <>
                      <b className="num">{games}</b> GP · <b className="num">{f1(points)}</b> PTS
                    </>
                  )}
                </span>
                {s === value && (
                  <svg className="season-check" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
                    <path d="M2.5 7.5l3 3 6-7" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
