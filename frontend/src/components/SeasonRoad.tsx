import { Link, useNavigate } from "react-router-dom";
import type { SeasonGame } from "../api";
import { day } from "../lib/format";
import { isWin } from "../lib/stretch";
import { useReplay } from "../state/replay";
import { DayChange, useDayChange } from "./DayChange";
import { TeamLogo } from "./Media";
import { PlayControl } from "./PlayControl";
import { WinLoss } from "./ui";
import { SeasonRibbon } from "./charts";

const BEHIND = 5;
const AHEAD = 5;

// Where the team is in its season: the last results, the game of today with the way forward, and what comes after it.
// The bars above it are the whole season, and a press on a played one looks back at it.
export function SeasonRoad() {
  const { games, played, opponent, gamePlan } = useReplay();
  const { asked, ask, cancel } = useDayChange();
  const navigate = useNavigate();
  const today = games[played];
  return (
    <section className="board fill replay road" aria-labelledby="day-h">
      <h2 id="day-h" className="sr-only">
        Season
      </h2>
      <div className="road-line">
        <ol className="road-past" aria-label="Last results">
          {games.slice(Math.max(0, played - BEHIND), played).map((g) => (
            <li key={g.game_id}>
              <Link to={`/season/game/${g.game_id}`} title={`Look back at ${opponent(g.opponent_id).name}`}>
                <Place g={g} />
                <span className="num">
                  <WinLoss won={isWin(g)} small /> {g.team_score}-{g.opponent_score}
                </span>
              </Link>
            </li>
          ))}
          {played === 0 && <li className="road-none">No game played yet</li>}
        </ol>
        <div className="road-now">
          {today ? (
            <p>
              Today, <b>{day(today.date)}</b>
              <small>
                Game {played + 1} of {games.length}
              </small>
            </p>
          ) : (
            <p>
              <b>All {games.length} games are played</b>
            </p>
          )}
          <PlayControl large main={!!today && !!gamePlan?.tried[gamePlan.current]?.own} />
        </div>
        <ol className="road-next" aria-label="Next games">
          {games.slice(played + 1, played + 1 + AHEAD).map((g) => (
            <li key={g.game_id}>
              <Place g={g} />
              <span>{day(g.date, false)}</span>
            </li>
          ))}
          {played + 1 >= games.length && <li className="road-none">{today ? "The last game of the season" : ""}</li>}
        </ol>
      </div>
      {asked === null ? (
        <SeasonRibbon games={games} played={played} abbr={(id) => opponent(id).abbr} onPick={(n) => (n > played ? ask(n - 1) : navigate(`/season/game/${games[n - 1]!.game_id}`))} />
      ) : (
        <DayChange asked={asked} cancel={cancel} />
      )}
    </section>
  );
}

function Place({ g }: { g: SeasonGame }) {
  const { opponent } = useReplay();
  return (
    <span className="road-place">
      <TeamLogo id={g.opponent_id} size={38} />
      <small>
        {g.home ? "vs" : "at"} {opponent(g.opponent_id).abbr}
      </small>
    </span>
  );
}
