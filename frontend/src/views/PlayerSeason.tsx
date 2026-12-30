import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { getGamePlayers, type PlayerGame, type PlayerHistory } from "../api";
import { TeamLogo } from "../components/Media";
import { Await, Empty, Segmented, StatusBadge } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { useSize } from "../hooks/useSize";
import { day, f1, gameCount, pct, season, signed } from "../lib/format";
import { useReplay } from "../state/replay";

export type Metric = "minutes" | "points" | "rebounds" | "assists";
export const METRICS: { id: Metric; label: string; short: string }[] = [
  { id: "minutes", label: "Minutes", short: "MIN" },
  { id: "points", label: "Points", short: "PTS" },
  { id: "rebounds", label: "Rebounds", short: "REB" },
  { id: "assists", label: "Assists", short: "AST" },
];

export const mean = (xs: number[]) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 0);

export function GameByGame({ games, teamId }: { games: PlayerGame[]; teamId: string }) {
  const [metric, setMetric] = useState<Metric>("points");
  const { opponent } = useReplay();
  const label = METRICS.find((m) => m.id === metric)!.label;
  // Drawn at the size of its box, so it can shrink without shrinking its text.
  const box = useRef<HTMLDivElement>(null);
  const { width: W, height: H } = useSize(box, 600, 180);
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
          <div ref={box} className="game-chart">
          <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${label} in each game of the season, average ${f1(average)}`}>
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
                  fill={g.team_id === teamId ? "var(--mint)" : "var(--dim)"}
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
          </div>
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

export function NextGame({ playerId, gameId }: { playerId: string; gameId: string }) {
  const { team, nextGame, opponent } = useReplay();
  const r = useResource(() => getGamePlayers(team.id, gameId), [team.id, gameId]);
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
        <div className="right">
          <Link className="btn small" to="/plan">
            Open the game plan
          </Link>
        </div>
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
                      `Not on the injury report${p.missed_games ? `, missed the last ${p.missed_games === 1 ? "game" : `${p.missed_games} games`}` : ""}`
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
                <table className="table" style={{ marginTop: 4 }}>
                  <thead>
                    <tr>
                      <th>Expected</th>
                      <th className="r">Value</th>
                      <th className="r">Likely range</th>
                      <th className="r">Last 10 avg</th>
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
              <div className="team-row" style={{ marginTop: 4 }}>
                <span>
                  Rest: <b className="num">{p.days_since_last_game === null ? "n/a" : `${p.days_since_last_game} day${p.days_since_last_game === 1 ? "" : "s"}`}</b>
                </span>
                <span>
                  Minutes in the last 7 days (3 games at most): <b className="num">{f1(p.fatigue)}</b>
                </span>
                <span>
                  Production, last 3 games against last 10: <b className={`num ${p.form > 0 ? "mint" : p.form < 0 ? "red" : ""}`}>{signed(p.form, 1)}</b>
                </span>
                {p.role && (
                  <span>
                    Role: <b>{p.role}</b>
                  </span>
                )}
              </div>
            </div>
          );
        }}
      </Await>
    </section>
  );
}

// For an earlier season, in place of the next game: the shooting and the +/- of the season, by team.
export function SeasonCard({ d }: { d: PlayerHistory }) {
  const { opponent } = useReplay();
  const rows = d.seasons.filter((s) => s.season_start === d.season_start);
  const played = d.games.filter((g) => g.played);
  const decided = played.filter((g) => g.team_score !== null && g.opponent_score !== null);
  const wins = decided.filter((g) => g.team_score! > g.opponent_score!).length;
  return (
    <section className="board">
      <header>
        <h2>Season in numbers</h2>
        <span className="note">{season(d.season_start)}, regular season</span>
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
                <span className="faint">{gameCount(s.games)}</span>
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
