import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getExpectedWins, getRoster } from "../api";
import { Histogram, SeasonRibbon } from "../components/charts";
import { Await, Empty, Src, Tabs, Term } from "../components/ui";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { useResource } from "../hooks/useResource";
import { addDaysIso, day, f1, gameCount, pct } from "../lib/format";
import { DayChange, useDayChange } from "../components/DayChange";
import { timesInTen } from "../lib/reasons";
import { useReplay } from "../state/replay";
import { SeasonErrors } from "./SeasonErrors";

const TABS = [
  { id: "results", label: "Results" },
  { id: "roster", label: "Roster" },
  { id: "errors", label: "Was the app right?" },
  { id: "wins", label: "How many wins?" },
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
            {played ? `Last ${last10.length}: ${w10}-${last10.length - w10}. ` : "No game played yet. "}
            {nextGame ? `Next: ${nextGame.home ? "against" : "at"} ${opponent(nextGame.opponent_id).city} ${opponent(nextGame.opponent_id).name}, ${day(nextGame.date)}.` : "The season is over."}
          </p>
        </div>
        {nextGame && (
          <div className="aside">
            <Link className="btn primary" to="/plan">
              Plan the {opponent(nextGame.opponent_id).name} game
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
          {tab === "wins" && (nextGame ? <Wins key={nextGame.game_id} gameId={nextGame.game_id} /> : <Empty title="No games left">The season is over on the day you chose. Choose an earlier day to look ahead.</Empty>)}
        </div>
      </section>
    </div>
  );
}

function Results() {
  const { games, played, opponent } = useReplay();
  const { asked, ask, cancel } = useDayChange();
  const recent = games.slice(Math.max(0, played - 6), played).reverse();
  const upcoming = games.slice(played, played + 5);
  return (
    <>
      <SeasonRibbon games={games} played={played} abbr={(id) => opponent(id).abbr} onPick={(n) => ask(n > played ? n - 1 : n)} />
      <div className="legend" style={{ margin: "4px 0 8px" }}>
        <span>
          <i className="swatch" style={{ background: "var(--mint)" }} /> Win: a taller bar is a bigger win
        </span>
        <span>
          <i className="swatch" style={{ background: "var(--ball)" }} /> Loss
        </span>
        <span>
          <i className="swatch" style={{ border: "1px solid var(--line-strong)" }} /> Not played yet
        </span>
        <span className="faint">Click a game to go to that day.</span>
      </div>
      <DayChange asked={asked} cancel={cancel} />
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
                      <Link to={`/season/game/${g.game_id}`} aria-label={`${g.team_score}-${g.opponent_score}, look back at this game`}>
                        {g.team_score}-{g.opponent_score}
                      </Link>
                      {g.overtime && <span className="dim"> OT</span>}
                    </td>
                    <td className="r back-link">
                      <Link to={`/season/game/${g.game_id}`} aria-label={`Look back at the game of ${day(g.date)}`}>
                        Look back
                      </Link>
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
                  <td className="r">{i === 0 ? <Link to="/plan">Plan</Link> : <span className="faint">Not played yet</span>}</td>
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
            Average per game for {team.city}, before {day(d.before)}. Players who left are not listed. Click a name to see the player.
          </p>
          <div className="scroll" tabIndex={0} role="region" aria-label="Roster">
            <table className="table fold">
              <thead>
                <tr>
                  <th>Player</th>
                  <th>Position</th>
                  <th className="r">Games</th>
                  <th className="r">Starts</th>
                  <th className="r">Minutes</th>
                  <th className="r">Points</th>
                  <th className="r">Rebounds</th>
                  <th className="r">Assists</th>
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
    <Await r={r} what="the rest of the season" slowNote="The app plays the rest of the season 10,000 times. The first time takes about 15 seconds or more, then it is quick.">
      {(d) => (
        <div className="wins-grid fill">
          <div style={{ display: "grid", gap: 14, alignContent: "start" }}>
            <p className="office-lead">
              {team.city} should finish with about{" "}
              <Src k="sim">
                <b className="mint">{d.simulated_mean.toFixed(0)} wins</b>
              </Src>
              .
            </p>
            <p className="dim">
              {d.wins_so_far} won, {gameCount(d.games_left)} left. The app <Term k="simulation">plays them {d.simulations.toLocaleString("en")} times</Term>: 9 times in 10, the season ends with {d.interval.low} to{" "}
              {d.interval.high} wins.
            </p>
            {target !== null && (
              <div className="board sunk">
                <label className="field">
                  <span className="office-question">
                    How many wins do you want? <b className="num">{target}</b>
                  </span>
                  <input type="range" min={d.wins_so_far} max={d.wins_so_far + d.games_left} value={target} onChange={(e) => setTarget(Number(e.target.value))} aria-valuetext={`${target} wins`} />
                </label>
                {d.target_probability !== null && (
                  <p style={{ marginTop: 8 }} aria-busy={r.status === "loading"}>
                    {team.city} gets {target} wins or more {timesInTen(d.target_probability)} (<Src k="sim">{pct(d.target_probability)}</Src>).{" "}
                    {target > d.wins_so_far && (
                      <span className="dim">
                        That takes {target - d.wins_so_far} wins in the last {gameCount(d.games_left)}.
                      </span>
                    )}
                  </p>
                )}
              </div>
            )}
            <p className="faint office-small">Uses only what is known before the next game. Later injuries and trades can change it.</p>
          </div>
          <div>
            <Histogram
              bars={(d.distribution ?? []).map((x) => ({ x: x.wins, y: x.simulated }))}
              marks={target === null ? [] : [{ x: target, label: `you want ${target}` }]}
              highlightFrom={target}
              label={`How often each number of wins happens, about ${d.simulated_mean.toFixed(0)} on average`}
              height={300}
            />
            <div className="legend">
              <span>Wins at the end of the season. A taller bar happens more often.</span>
              <span>
                <i className="swatch" style={{ background: "var(--mint)" }} /> Enough wins
              </span>
              <span>
                <i className="swatch" style={{ background: "var(--line-strong)" }} /> Too few
              </span>
            </div>
          </div>
        </div>
      )}
    </Await>
  );
}
