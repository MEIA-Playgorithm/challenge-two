import { useState } from "react";
import { Link } from "react-router-dom";
import { getPredictionErrors } from "../api";
import { TeamLogo } from "../components/Media";
import { Await, Empty, Src, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { ALGORITHM_NAME, day, gameCount, pct } from "../lib/format";
import { useReplay } from "../state/replay";

const SURE = 0.65; // the app is "sure" of a winner from this chance

// The tab "Was the app right?" of the Season page: what the app said before each played game, against what happened.
export function SeasonErrors({ played }: { played: number }) {
  const { team, games, opponent } = useReplay();
  const [stats, setStats] = useState(false);
  const r = useResource(() => getPredictionErrors(team.id), [team.id]);
  const cutoff = games[played]?.date ?? "9999";
  const scores = new Map(games.map((g) => [g.game_id, g]));
  return (
    <Await
      r={r}
      what="the check of the predictions"
      slowNote="The app compares every game with its prediction. The first time can take some minutes."
      isEmpty={(d) => d.games.filter((g) => g.date < cutoff).length === 0}
      empty={<Empty title="Nothing to check yet">The check starts after your first game.</Empty>}
    >
      {(d) => {
        const gs = d.games.filter((g) => g.date < cutoff);
        const n = gs.length;
        const avg = (f: (g: (typeof gs)[number]) => number) => gs.reduce((a, g) => a + f(g), 0) / n;
        const sum = (f: (g: (typeof gs)[number]) => number) => gs.reduce((a, g) => a + f(g), 0);
        const right = gs.filter((g) => g.correct).length;
        const wins = gs.filter((g) => g.won).length;
        const simple = Math.max(wins, n - wins);
        const sure = gs.filter((g) => Math.max(g.win_chance, 1 - g.win_chance) >= SURE);
        const sureRight = sure.filter((g) => g.correct).length;
        const total = sum((g) => g.availability.total);
        return (
          <>
            <p className="office-lead">
              The app picked the right winner in{" "}
              <Src k="errors">
                <b className="mint">
                  {right} of {n}
                </b>
              </Src>{" "}
              {team.city} games. {n < 10 ? "It is too early to judge. For now that is" : "That is"}{" "}
              {Math.abs(right - simple) <= Math.max(1, Math.round(n * 0.03)) ? "about the same as" : right > simple ? "better than" : "worse than"} always picking{" "}
              {team.city} to {wins >= n - wins ? "win" : "lose"} ({simple} of {n}).
            </p>
            <div className="office-cards">
              <div className="board sunk">
                <h3>When the app was sure</h3>
                <p>
                  {sure.length ? (
                    <>
                      It was right in <b>{sureRight} of {sure.length}</b> games where it gave a team {pct(SURE)} or more.
                    </>
                  ) : (
                    <>No game yet where it gave a team {pct(SURE)} or more.</>
                  )}
                </p>
              </div>
              <div className="board sunk">
                <h3>Points of a player</h3>
                <p>
                  It misses by about <b>{avg((g) => g.stats.points).toFixed(0)} points</b> per game on average, up or down.
                </p>
              </div>
              <div className="board sunk">
                <h3>Who plays</h3>
                <p>
                  It was right for <b>{pct(sum((g) => g.availability.hits) / total)}</b> of the players. Expecting everybody to play gives {pct(sum((g) => g.availability.played) / total)}.
                </p>
              </div>
            </div>
            <div className="office-row">
              <button className="btn small" aria-expanded={stats} aria-controls="office-stats" onClick={() => setStats((s) => !s)}>
                {stats ? "Hide the statistics" : "Show the statistics"}
              </button>
              <Link to="/models">Can I trust the app?</Link>
            </div>
            <div id="office-stats" hidden={!stats}>
              <div className="stats">
                <div className="stat">
                  <small>
                    <Term k="logLoss">Log loss</Term> (coin flip 0.693)
                  </small>
                  <strong>{avg((g) => g.log_loss).toFixed(3)}</strong>
                </div>
                <div className="stat">
                  <small>
                    <Term k="brier">Brier score</Term> (coin flip 0.25)
                  </small>
                  <strong>{avg((g) => g.brier).toFixed(3)}</strong>
                </div>
                <div className="stat">
                  <small>
                    <Term k="mae">MAE</Term> points, rebounds, assists
                  </small>
                  <strong>
                    {avg((g) => g.stats.points).toFixed(2)} / {avg((g) => g.stats.rebounds).toFixed(2)} / {avg((g) => g.stats.assists).toFixed(2)}
                  </strong>
                </div>
              </div>
              <p className="faint office-small" style={{ marginTop: 6 }}>
                Win chance: {ALGORITHM_NAME[d.game_result_algorithm]}. Players: {ALGORITHM_NAME[d.player_algorithm]}. {gameCount(n)}, each predicted from earlier games only.
              </p>
            </div>
            <div className="scroll" tabIndex={0} role="region" aria-label="Every game and its prediction" style={{ marginTop: 10 }}>
              <table className="table fold">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Opponent</th>
                    <th>The app said</th>
                    <th>What happened</th>
                    <th>The app was</th>
                    {stats && <th className="r">Log loss</th>}
                    {stats && <th className="r">Points MAE</th>}
                  </tr>
                </thead>
                <tbody>
                  {[...gs].reverse().map((g) => {
                    const real = scores.get(g.game_id);
                    const opp = opponent(g.opponent_id);
                    return (
                      <tr key={g.game_id}>
                        <td className="num dim">{day(g.date)}</td>
                        <td>
                          <span className="with-media">
                            {g.home ? "vs" : "at"} <TeamLogo id={g.opponent_id} /> {opp.name}
                          </span>
                        </td>
                        <td data-label="The app said">
                          {g.win_chance >= 0.5 ? team.name : opp.name} win, <span className="num">{pct(Math.max(g.win_chance, 1 - g.win_chance))}</span>
                        </td>
                        <td data-label="What happened">
                          {g.won ? "Won" : "Lost"} {real && <span className="num">{real.team_score}-{real.opponent_score}</span>}
                        </td>
                        <td>
                          <span className={`badge ${g.correct ? "ok" : "bad"}`}>{g.correct ? "Right" : "Wrong"}</span>
                        </td>
                        {stats && <td className="r num" data-label="Log loss">{g.log_loss.toFixed(3)}</td>}
                        {stats && <td className="r num" data-label="Points MAE">{g.stats.points.toFixed(2)}</td>}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </>
        );
      }}
    </Await>
  );
}
