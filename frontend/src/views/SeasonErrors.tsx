import { getPredictionErrors } from "../api";
import { TeamLogo } from "../components/Media";
import { Await, Empty, Src, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { ALGORITHM_NAME, day, gameCount, pct } from "../lib/format";
import { useReplay } from "../state/replay";

// The Prediction errors tab of the Season page: the predictions of the played games against what happened.
export function SeasonErrors({ played }: { played: number }) {
  const { team, games } = useReplay();
  const r = useResource(() => getPredictionErrors(team.id), [team.id]);
  const cutoff = games[played]?.date ?? "9999";
  return (
    <Await
      r={r}
      what="prediction errors"
      slowNote="The backend scores every game, so this can take some minutes."
      isEmpty={(d) => d.games.filter((g) => g.date < cutoff).length === 0}
      empty={<Empty title="Nothing to score yet">Errors appear after the first game is played.</Empty>}
    >
      {(d) => {
        const gs = d.games.filter((g) => g.date < cutoff);
        const n = gs.length;
        const avg = (f: (g: (typeof gs)[number]) => number) => gs.reduce((a, g) => a + f(g), 0) / n;
        const hits = gs.reduce((a, g) => a + g.availability.hits, 0);
        const total = gs.reduce((a, g) => a + g.availability.total, 0);
        const playedRows = gs.reduce((a, g) => a + g.availability.played, 0);
        return (
          <>
            <p className="dim" style={{ marginBottom: 14, fontSize: 14 }}>
              {gameCount(n)} scored, all before the replay point. Win model: {ALGORITHM_NAME[d.game_result_algorithm]}. Player model: {ALGORITHM_NAME[d.player_algorithm]}.
            </p>
            <div className="stats">
              <div className="stat">
                <small>Win calls right</small>
                <strong>
                  <Src k="errors">{pct(avg((g) => (g.correct ? 1 : 0)))}</Src> <span className="dim" style={{ fontSize: 16 }}>({gs.filter((g) => g.correct).length} of {n})</span>
                </strong>
              </div>
              <div className="stat">
                <small>
                  <Term k="logLoss">Log loss</Term> (coin flip 0.693)
                </small>
                <strong>
                  <Src k="errors">{avg((g) => g.log_loss).toFixed(3)}</Src>
                </strong>
              </div>
              <div className="stat">
                <small>
                  <Term k="brier">Brier score</Term> (coin flip 0.25)
                </small>
                <strong>
                  <Src k="errors">{avg((g) => g.brier).toFixed(3)}</Src>
                </strong>
              </div>
              <div className="stat">
                <small>Plays or not, right</small>
                <strong>
                  <Src k="errors" extra="The chance to play rule, scored on who got minutes.">{pct(hits / total)}</Src> <span className="dim" style={{ fontSize: 16 }}>always plays: {pct(playedRows / total)}</span>
                </strong>
              </div>
              <div className="stat">
                <small>
                  <Term k="mae">MAE</Term> points, rebounds, assists
                </small>
                <strong>
                  <Src k="errors" extra="Player stats model, mean absolute error per player per game.">
                    {avg((g) => g.stats.points).toFixed(2)} / {avg((g) => g.stats.rebounds).toFixed(2)} / {avg((g) => g.stats.assists).toFixed(2)}
                  </Src>
                </strong>
              </div>
            </div>
            <div className="scroll" tabIndex={0} role="region" aria-label="Scored games" style={{ marginTop: 16 }}>
              <table className="table fold">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Opponent</th>
                    <th className="r">
                      <Src k="win">Win chance</Src>
                    </th>
                    <th>Result</th>
                    <th>Call</th>
                    <th className="r">
                      <Src k="errors">Log loss</Src>
                    </th>
                    <th className="r">
                      <Src k="errors">Points MAE</Src>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {[...gs].reverse().map((g) => (
                    <tr key={g.game_id}>
                      <td className="num dim">{day(g.date)}</td>
                      <td>
                        <span className="with-media">
                          {g.home ? "vs" : "at"} <TeamLogo id={g.opponent_id} /> <OppName id={g.opponent_id} />
                        </span>
                      </td>
                      <td className="r num" data-label="Win chance">{pct(g.win_chance)}</td>
                      <td data-label="Result">{g.won ? "Won" : "Lost"}</td>
                      <td data-label="Call">
                        <span className={`badge ${g.correct ? "ok" : "bad"}`}>{g.correct ? "Right" : "Wrong"}</span>
                      </td>
                      <td className="r num" data-label="Log loss">{g.log_loss.toFixed(3)}</td>
                      <td className="r num" data-label="Points MAE">{g.stats.points.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        );
      }}
    </Await>
  );
}

function OppName({ id }: { id: string }) {
  const { opponent } = useReplay();
  return <>{opponent(id).name}</>;
}
