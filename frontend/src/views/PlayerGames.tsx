import { Link } from "react-router-dom";
import type { PlayerGame } from "../api";
import { TeamLogo } from "../components/Media";
import { Empty, WinLoss } from "../components/ui";
import { day, f1 } from "../lib/format";
import { useReplay } from "../state/replay";

export function PlayerGames({ games, teamId, startsKnown }: { games: PlayerGame[]; teamId: string; startsKnown: boolean }) {
  const { opponent, games: mine, played } = useReplay();
  const ours = new Set(mine.slice(0, played).map((g) => g.game_id)); // only these have a Look back
  const rows = games.slice().reverse();
  return (
    <section className="board">
      <header>
        <h2>All games</h2>
        <span className="note">
          He played {games.filter((g) => g.played).length} of {games.length} games
        </span>
      </header>
      {games.length === 0 ? (
        <Empty title="No games yet">The list fills in after his first game.</Empty>
      ) : (
        <div className="scroll" tabIndex={0} role="region" aria-label="Games">
          <table className="table fold">
            <thead>
              <tr>
                <th>Date</th>
                <th>Opponent</th>
                <th>Result</th>
                <th>Role</th>
                <th className="r">Minutes</th>
                <th className="r">Points</th>
                <th className="r">Rebounds</th>
                <th className="r">Assists</th>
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
                        {g.team_id !== teamId && <span className="faint"> (with {opponent(g.team_id).abbr})</span>}
                      </span>
                    </td>
                    <td data-label="Result">
                      {won !== null && (
                        <span className="with-media">
                          <WinLoss won={won} />
                          {ours.has(g.game_id) ? (
                            <Link className="num" to={`/season/game/${g.game_id}?view=box`} aria-label={`${g.team_score}-${g.opponent_score}, see the box score`}>
                              {g.team_score}-{g.opponent_score}
                            </Link>
                          ) : (
                            <span className="num dim">
                              {g.team_score}-{g.opponent_score}
                            </span>
                          )}
                        </span>
                      )}
                    </td>
                    <td className="dim" data-label="Role">{g.played ? (!startsKnown ? "Played" : g.start ? "Starter" : "Bench") : "Did not play"}</td>
                    <td className="r num" data-label="Min">{g.played ? f1(g.minutes) : "-"}</td>
                    <td className="r num" data-label="Pts">{g.played ? g.points : "-"}</td>
                    <td className="r num" data-label="Reb">{g.played ? g.rebounds : "-"}</td>
                    <td className="r num" data-label="Ast">{g.played ? g.assists : "-"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
