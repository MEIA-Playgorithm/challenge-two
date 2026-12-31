import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { getGamePlayers, type PlayerGame, type PlayerHistory, type Range } from "../api";
import { TeamLogo } from "../components/Media";
import { Await, Empty, Segmented, StatusBadge } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { useSize } from "../hooks/useSize";
import { day, f1, gameCount, pct, playWords, season, signed } from "../lib/format";
import { shortReason } from "../lib/reasons";
import { useReplay } from "../state/replay";

export type Metric = "minutes" | "points" | "rebounds" | "assists";
export const METRICS: { id: Metric; label: string; short: string }[] = [
  { id: "minutes", label: "Minutes", short: "Minutes" },
  { id: "points", label: "Points", short: "Points" },
  { id: "rebounds", label: "Rebounds", short: "Rebounds" },
  { id: "assists", label: "Assists", short: "Assists" },
];

export const mean = (xs: number[]) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 0);

// The data of some earlier seasons has no starting lineups: every player then has 0 starts, and the page must not say "bench".
export const knowsStarts = (games: PlayerGame[], current: boolean) => current || games.some((g) => g.start);

export function GameByGame({ games, teamId, startsKnown }: { games: PlayerGame[]; teamId: string; startsKnown: boolean }) {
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
                  fill={g.team_id === teamId ? "var(--us)" : "var(--dim)"}
                  opacity={g.start || !startsKnown ? 0.85 : 0.5}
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
              <polyline fill="none" stroke="var(--chalk)" strokeWidth="2" points={rolling.map(([x, v]) => `${x},${Y(v)}`).join(" ")} />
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
            {games.some((g) => g.played && g.start) && (
              <span>
                <i className="swatch" style={{ background: "var(--us)" }} /> Started
              </span>
            )}
            {startsKnown && games.some((g) => g.played && !g.start) && (
              <span>
                <i className="swatch" style={{ background: "var(--us)", opacity: 0.5 }} /> From the bench
              </span>
            )}
            {games.some((g) => !g.played) && (
              <span>
                <i className="swatch" style={{ background: "var(--red)" }} /> Did not play
              </span>
            )}
            <span>
              <i className="swatch" style={{ background: "var(--chalk)" }} /> Average of the last 5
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

const FORM = 3; // a smaller change of his recent production is not worth a line

// The real results of the team this season, with him and without him.
function WithAndWithout({ games }: { games: PlayerHistory["games"] }) {
  const { team, games: season, played } = useReplay();
  const with_ = new Set(games.filter((g) => g.played).map((g) => g.game_id));
  const past = season.slice(0, played);
  const rows = [
    { name: "With him", list: past.filter((g) => with_.has(g.game_id)) },
    { name: "Without him", list: past.filter((g) => !with_.has(g.game_id)) },
  ].filter((r) => r.list.length > 0);
  if (!rows.length) return null;
  return (
    <>
      <h3 className="plan-h3">{team.city} this season</h3>
      <table className="table">
        <thead>
          <tr>
            <th></th>
            <th className="r">Games</th>
            <th className="r">Won</th>
            <th className="r">Average result</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ name, list }) => {
            const margin = mean(list.map((g) => g.team_score - g.opponent_score));
            return (
              <tr key={name}>
                <td>{name}</td>
                <td className="r num">{list.length}</td>
                <td className="r num">{list.filter((g) => g.team_score > g.opponent_score).length}</td>
                <td className="r num">{signed(margin, 1)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="faint">These games also differ in opponents and in who else played, so this is not only his effect.</p>
    </>
  );
}

export function NextGame({ playerId, gameId, games }: { playerId: string; gameId: string; games: PlayerHistory["games"] }) {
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
      <Await r={r} what="the next game" isEmpty={(d) => !d.players.some((p) => p.player_id === playerId)} empty={<Empty title="Not on the list">He is not on the list of players for this game.</Empty>}>
        {(d) => {
          const p = d.players.find((x) => x.player_id === playerId)!;
          const m = p.minutes_prediction;
          const reason = p.status_reason ? shortReason(p.status_reason) : null;
          const chance = playWords(p);
          if (p.availability === 0) {
            return (
              <div className="office-next">
                <p className="office-lead">
                  {p.status === "Out" ? (
                    <>
                      He does <b className="red">not play</b>.
                    </>
                  ) : (
                    <>
                      He is <b className="red">not expected to play</b>
                      {chance ? `: ${chance}` : ""}.
                    </>
                  )}
                </p>
                <p className="dim">
                  {p.status ? `The injury report lists him as ${p.status.toLowerCase()}${reason ? `: ${reason}` : ""}.` : `He is not on the injury report, but he missed the last ${p.missed_games >= 10 ? "10 games or more" : gameCount(p.missed_games)}.`}{" "}
                  If you know better, change it in the game plan.
                </p>
                <WithAndWithout games={games} />
              </div>
            );
          }
          return (
            <div className="office-next">
              <p className="office-lead">
                {p.ranges ? (
                  <>
                    Expect about <b className="mint">{Math.round(p.ranges.points.value)} points</b>
                    {m ? ` in ${Math.round(m.value)} minutes.` : ", his recent average."}
                  </>
                ) : (
                  "He can play, but he has no numbers yet this season."
                )}
              </p>
              {p.status && p.status !== "Available" && (
                <p>
                  <StatusBadge status={p.status} availability={p.availability} /> {reason}
                </p>
              )}
              {p.ranges && (
                <table className="table">
                  <thead>
                    <tr>
                      <th></th>
                      <th className="r">Expected</th>
                      <th className="r">8 games in 10</th>
                      <th className="r">Last 10 games</th>
                    </tr>
                  </thead>
                  <tbody>
                    {m && <ExpectedRow name="Minutes" r={m} recent={p.minutes} />}
                    <ExpectedRow name="Points" r={p.ranges.points} recent={p.points} />
                    <ExpectedRow name="Rebounds" r={p.ranges.rebounds} recent={p.rebounds} />
                    <ExpectedRow name="Assists" r={p.ranges.assists} recent={p.assists} />
                  </tbody>
                </table>
              )}
              <ul className="office-notes">
                {p.role && (
                  <li>
                    Type of player: <b>{p.role}</b>
                  </li>
                )}
                {p.days_since_last_game !== null && (
                  <li>
                    {p.days_since_last_game > 14 ? (
                      "Has not played for more than 2 weeks"
                    ) : (
                      <>
                        {p.days_since_last_game <= 1 ? "Played the day before" : `Last played ${p.days_since_last_game} days before this game`}, with <b>{Math.round(p.fatigue)} minutes</b> in the last 7 days
                      </>
                    )}
                  </li>
                )}
                {Math.abs(p.form) >= FORM && (
                  <li>
                    <b className={p.form > 0 ? "mint" : "red"}>{p.form > 0 ? "Better" : "Worse"}</b> in his last 3 games than in his last 10
                  </li>
                )}
              </ul>
            </div>
          );
        }}
      </Await>
    </section>
  );
}

function ExpectedRow({ name, r, recent }: { name: string; r: Range; recent: number | null }) {
  return (
    <tr>
      <td>{name}</td>
      <td className="r num">
        <b>{f1(r.value)}</b>
      </td>
      <td className="r num dim">
        {r.low.toFixed(0)} to {r.high.toFixed(0)}
      </td>
      <td className="r num dim">{f1(recent)}</td>
    </tr>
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
        <h2>The season in numbers</h2>
        <span className="note">{season(d.season_start)}, regular season</span>
      </header>
      {rows.length === 0 ? (
        <Empty title="No season totals">The data has no totals for this season.</Empty>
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
                  <small>Shots made</small>
                  <strong className="num">{s.fg_pct === null ? "-" : pct(s.fg_pct, 1)}</strong>
                </div>
                <div className="stat">
                  <small>3-pointers made</small>
                  <strong className="num">{s.three_pct === null ? "-" : pct(s.three_pct, 1)}</strong>
                </div>
                <div className="stat">
                  <small>Team score with him on court, per game</small>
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
