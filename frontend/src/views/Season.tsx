import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getExpectedWins, getRoster } from "../api";
import { Histogram, SeasonRibbon } from "../components/charts";
import { Await, Empty, Src, Tabs, Term } from "../components/ui";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { useResource } from "../hooks/useResource";
import { addDaysIso, day, f1, gameCount, pct } from "../lib/format";
import { useReplay } from "../state/replay";
import { SeasonErrors } from "./SeasonErrors";

const TABS = [
  { id: "results", label: "Results" },
  { id: "roster", label: "Roster" },
  { id: "errors", label: "Prediction errors" },
  { id: "wins", label: "Expected wins" },
] as const;
type Tab = (typeof TABS)[number]["id"];

export function SeasonView() {
  const [params, setParams] = useSearchParams();
  const tab = (TABS.find((t) => t.id === params.get("tab"))?.id ?? "results") as Tab;
  const { team, played, games, nextGame, opponent, season } = useReplay();
  const past = games.slice(0, played);
  const wins = past.filter((g) => g.team_score > g.opponent_score).length;
  const last10 = past.slice(-10);
  const w10 = last10.filter((g) => g.team_score > g.opponent_score).length;
  const before = nextGame?.date ?? addDaysIso(games[games.length - 1]?.date ?? "2026-04-13", 1);

  return (
    <div className="page">
      <section className="answer">
        <div>
          <h1>
            {team.city} is <b className="num">{wins}-{played - wins}</b> after {gameCount(played)}.
          </h1>
          <p className="sub">
            {played ? `Last 10: ${w10}-${last10.length - w10}. ` : "No game played yet. "}
            {nextGame ? `Next: ${nextGame.home ? "vs" : "at"} ${opponent(nextGame.opponent_id).city} ${opponent(nextGame.opponent_id).name}, ${day(nextGame.date)}.` : "The season is over."}
          </p>
        </div>
        {nextGame && (
          <div className="aside">
            <Link className="btn primary" to="/plan">
              Plan {opponent(nextGame.opponent_id).name}
            </Link>
          </div>
        )}
      </section>

      <section className="board fill">
        <Tabs id="season" label="Season views" value={tab} onChange={(id) => setParams((p) => (p.set("tab", id), p))} tabs={TABS.map((t) => [t.id, t.label] as const)} />
        <div role="tabpanel" id="season-panel" aria-labelledby={`season-tab-${tab}`}>
          {tab === "results" && (
            <Await r={season} what="the season" isEmpty={(d) => d.games.length === 0} empty={<Empty title="No games in this season">The schedule is empty for this team.</Empty>}>
              {() => <Results />}
            </Await>
          )}
          {tab === "roster" && <Roster before={before} />}
          {tab === "errors" && <SeasonErrors played={played} />}
          {tab === "wins" && (nextGame ? <Wins key={nextGame.game_id} gameId={nextGame.game_id} /> : <Empty title="No games left">Move the replay point back to simulate the rest of the season.</Empty>)}
        </div>
      </section>
      {tab === "results" && (
        <p className="faint" style={{ fontSize: 13 }}>
          Click a bar to move the replay point after that game. Moving it clears your plans for the next game.
        </p>
      )}
    </div>
  );
}

function Results() {
  const { games, played, opponent, setPlayed } = useReplay();
  const recent = games.slice(Math.max(0, played - 6), played).reverse();
  const upcoming = games.slice(played, played + 5);
  return (
    <>
      <SeasonRibbon games={games} played={played} abbr={(id) => opponent(id).abbr} onPick={setPlayed} />
      <div className="legend" style={{ margin: "4px 0 8px" }}>
        <span>
          <i className="swatch" style={{ background: "var(--mint)" }} /> Win, bar up by the margin
        </span>
        <span>
          <i className="swatch" style={{ background: "var(--ball)" }} /> Loss, bar down
        </span>
        <span>
          <i className="swatch" style={{ border: "1px solid var(--line-strong)" }} /> Not played at this replay point
        </span>
      </div>
      <div className="grid-2 results-lists">
        <div>
          <h3 className="dim" style={{ fontSize: 14, fontWeight: 500, marginBottom: 6 }}>
            Last games
          </h3>
          <table className="table">
            <tbody>
              {recent.length === 0 && (
                <tr>
                  <td className="dim">No game played yet.</td>
                </tr>
              )}
              {recent.map((g) => {
                const won = g.team_score > g.opponent_score;
                return (
                  <tr key={g.game_id}>
                    <td className="num dim">{day(g.date)}</td>
                    <td>
                      <span className="with-media">
                      {g.home ? "vs" : "at"} <TeamLogo id={g.opponent_id} /> {opponent(g.opponent_id).city} {opponent(g.opponent_id).name}
                    </span>
                    </td>
                    <td>
                      <span className={`badge plain ${won ? "ok" : "bad"}`}>{won ? "W" : "L"}</span>
                    </td>
                    <td className="r num">
                      {g.team_score}-{g.opponent_score}
                      {g.overtime && <span className="dim"> OT</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div>
          <h3 className="dim" style={{ fontSize: 14, fontWeight: 500, marginBottom: 6 }}>
            Coming up
          </h3>
          <table className="table">
            <tbody>
              {upcoming.map((g, i) => (
                <tr key={g.game_id}>
                  <td className="num dim">{day(g.date)}</td>
                  <td>
                    <span className="with-media">
                      {g.home ? "vs" : "at"} <TeamLogo id={g.opponent_id} /> {opponent(g.opponent_id).city} {opponent(g.opponent_id).name}
                    </span>
                  </td>
                  <td className="r">{i === 0 ? <Link to="/plan">Plan</Link> : <span className="faint">Result hidden</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

function Roster({ before }: { before: string }) {
  const { team } = useReplay();
  const r = useResource(() => getRoster(team.id, before), [team.id, before]);
  return (
    <Await r={r} what="the roster" isEmpty={(d) => d.players.length === 0} empty={<Empty title="Nobody has played yet">The roster fills in after the first game.</Empty>}>
      {(d) => (
        <>
          <p className="dim" style={{ marginBottom: 10, fontSize: 14 }}>
            Averages from {team.city} games before {day(d.before)}. A player who has since played for another team is not listed. Click a name to open the player.
          </p>
          <div className="scroll" tabIndex={0} role="region" aria-label="Roster">
            <table className="table fold">
              <thead>
                <tr>
                  <th>Player</th>
                  <th>Pos</th>
                  <th className="r">Games</th>
                  <th className="r">Starts</th>
                  <th className="r">Min</th>
                  <th className="r">Pts</th>
                  <th className="r">Reb</th>
                  <th className="r">Ast</th>
                  <th className="r">Last game</th>
                </tr>
              </thead>
              <tbody>
                {d.players.map((p) => (
                  <tr key={p.player_id}>
                    <td className="name">
                      <span className="with-media">
                        <PlayerAvatar id={p.player_id} size={26} />
                        <Link to={`/season/player/${p.player_id}`}>{p.name}</Link>
                      </span>
                    </td>
                    <td data-label="Pos">{p.position ?? "n/a"}</td>
                    <td className="r num" data-label="Games">{p.games}</td>
                    <td className="r num" data-label="Starts">{p.starts}</td>
                    <td className="r num" data-label="Min">{f1(p.minutes)}</td>
                    <td className="r num" data-label="Pts">{f1(p.points)}</td>
                    <td className="r num" data-label="Reb">{f1(p.rebounds)}</td>
                    <td className="r num" data-label="Ast">{f1(p.assists)}</td>
                    <td className="r num dim" data-label="Last game">{day(p.last_game_date)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </Await>
  );
}

function Wins({ gameId }: { gameId: string }) {
  const { team } = useReplay();
  const [target, setTarget] = useState<number | null>(null); // null until the first answer gives the expected wins
  const r = useResource(() => getExpectedWins(team.id, gameId, target), [team.id, gameId, target]);
  useEffect(() => {
    if (target === null && r.data) setTarget(Math.round(r.data.simulated_mean));
  }, [target, r.data]);
  return (
    <Await r={r} what="the season simulation" slowNote="The first run can take some minutes. The backend keeps the result while it runs.">
      {(d) => (
        <div className="wins-grid fill">
          <div style={{ display: "grid", gap: 16, alignContent: "start" }}>
            <p className="big-num">
              <Src k="sim">{d.simulated_mean.toFixed(0)}</Src> <span style={{ fontSize: 22, fontWeight: 500 }} className="dim">expected wins</span>
            </p>
            <p className="dim">
              90% range <Src k="sim">{d.interval.low} to {d.interval.high}</Src> wins. {d.wins_so_far} already won, {gameCount(d.games_left)} left. <Term k="simulation">{d.simulations.toLocaleString("en")} simulated seasons</Term>, seed {d.seed}.
            </p>
            {target !== null && (
              <label className="field">
                <span>
                  <Term k="target">Win target</Term>: <b className="num" style={{ color: "var(--chalk)" }}>{target}</b> wins
                </span>
                <input type="range" min={d.wins_so_far} max={82} value={target} onChange={(e) => setTarget(Number(e.target.value))} aria-valuetext={`${target} wins`} />
              </label>
            )}
            {target !== null && d.target_probability !== null && (
              <div className="stat">
                <small>Chance to reach {target} wins</small>
                <strong className="mint" style={{ fontSize: 40 }}>
                  <Src k="sim">{pct(d.target_probability)}</Src>
                </strong>
              </div>
            )}
            <p className="faint" style={{ fontSize: 13 }}>
              The real final total is never shown. Later games use only what is known on the day of the next game.
            </p>
          </div>
          <div>
            <Histogram
              bars={(d.distribution ?? []).map((x) => ({ x: x.wins, y: x.simulated }))}
              marks={target === null ? [] : [{ x: target, label: `target ${target}` }]}
              highlightFrom={target}
              label={`Final wins distribution, mean ${d.simulated_mean}`}
              height={220}
            />
            <div className="legend">
              <span>
                <i className="swatch" style={{ background: "var(--mint)" }} /> Seasons that reach the target
              </span>
              <span>
                <i className="swatch" style={{ background: "var(--line-strong)" }} /> Seasons below it
              </span>
            </div>
          </div>
        </div>
      )}
    </Await>
  );
}
