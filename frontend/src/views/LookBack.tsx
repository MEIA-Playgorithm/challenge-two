import { Link, useParams } from "react-router-dom";
import { getBoxScore, getGamePlayers, getGameRead, type BoxScore, type GamePlayers, type GameRead } from "../api";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { Await, Empty, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, lastName, nameList, pct } from "../lib/format";
import { useReplay } from "../state/replay";

const MINUTES = 240; // the minutes that a plan shares out
const CLOSE = 6; // up to this many minutes, the plan and the coach agree about a player
const BRIEF = 5; // under this, a player only closed a quarter or the game
const LARGEST = 48; // the end of a bar of minutes

type Row = { id: string; name: string; planned: number; real: number; points: number | null; expected: number | null };

// Everybody who was in the plan or in the game, the most real minutes first.
function rowsOf(read: GameRead, box: BoxScore, roster: GamePlayers): Row[] {
  const planned = new Map(read.options[0]?.score.result.plan?.minutes.map((m) => [m.player_id, m.minutes] as const));
  const real = new Map(box.players.filter((p) => p.played).map((p) => [p.player_id, p] as const));
  const before = new Map(roster.players.map((p) => [p.player_id, p] as const));
  return [...new Set([...planned.keys(), ...real.keys()])]
    .map((id) => ({
      id,
      name: real.get(id)?.name ?? before.get(id)?.name ?? "Unknown",
      planned: planned.get(id) ?? 0,
      real: real.get(id)?.minutes ?? 0,
      points: real.get(id)?.points ?? null,
      expected: before.get(id)?.prediction?.points ?? null,
    }))
    .sort((a, b) => b.real - a.real || b.planned - a.planned);
}

// A played game: the plan that the app makes from what was known before it, next to what the coach did.
export function LookBackView() {
  const { gameId = "" } = useParams();
  const { team, games, played, opponent } = useReplay();
  const index = games.findIndex((g) => g.game_id === gameId);
  const game = games[index];
  if (!game || index >= played)
    return (
      <div className="page">
        <Empty
          title={game ? "This game is not played yet" : "No such game"}
          action={
            <Link className="btn" to="/season">
              See the season
            </Link>
          }
        >
          {game ? "You can look back at a game after its day." : `${team.city} has no game with this address.`}
        </Empty>
      </div>
    );
  const them = opponent(game.opponent_id);
  const [earlier, later] = [games[index - 1], index + 1 < played ? games[index + 1] : undefined];
  const won = game.team_score > game.opponent_score;
  return (
    <div className="page">
      <section className="answer">
        <TeamLogo id={game.opponent_id} size={48} />
        <div>
          <h1>
            {team.city} {won ? "beat" : "lost to"} {them.city}{" "}
            <b className="num">
              {game.team_score}-{game.opponent_score}
            </b>
            .
          </h1>
          <p className="sub">
            {day(game.date)}, {game.home ? "at home" : "away"}
            {game.overtime ? ", after overtime" : ""}. The plan uses only what was known before the game.
          </p>
        </div>
        <div className="aside">
          {earlier && (
            <Link className="btn" to={`/season/game/${earlier.game_id}`}>
              Game before
            </Link>
          )}
          {later && (
            <Link className="btn" to={`/season/game/${later.game_id}`}>
              Game after
            </Link>
          )}
        </div>
      </section>
      <LookBack key={gameId} gameId={gameId} won={won} overtime={game.overtime} />
    </div>
  );
}

function LookBack({ gameId, won, overtime }: { gameId: string; won: boolean; overtime: boolean }) {
  const { team } = useReplay();
  const r = useResource(async () => {
    const [read, box, roster] = await Promise.all([getGameRead(team.id, gameId), getBoxScore(team.id, gameId), getGamePlayers(team.id, gameId)]);
    return { read, box, roster };
  }, [team.id, gameId]);
  return (
    <Await r={r} what="the plan and the real game">
      {(d) => <Compared rows={rowsOf(d.read, d.box, d.roster)} read={d.read} won={won} overtime={overtime} />}
    </Await>
  );
}

function Compared({ rows, read, won, overtime }: { rows: Row[]; read: GameRead; won: boolean; overtime: boolean }) {
  const { team } = useReplay();
  const chance = read.win.win_probability;
  const level = Math.round(chance * 100) === 50;
  const right = chance > 0.5 === won;
  const noPlan = !read.options[0]?.score.result.plan;
  const shared = Math.round(rows.reduce((sum, r) => sum + Math.min(r.planned, r.real), 0));
  const absent = rows.filter((r) => r.planned > 0 && r.real === 0);
  const surprise = rows.filter((r) => r.planned === 0 && r.real >= BRIEF);
  const names = (list: Row[]) => nameList(list.map((r) => lastName(r.name)));
  return (
    <div className="back-grid fill">
      <section className="board" aria-labelledby="back-h">
        <header>
          <h2 id="back-h">What we can learn</h2>
        </header>
        <h3>The winner</h3>
        <p>
          The app gave {team.city} <Src k="win">{pct(chance)}</Src>. {level ? "It saw a level game." : right ? "It was right." : "It was wrong this time."}
        </p>
        <h3>The minutes</h3>
        {noPlan ? (
          <p>The app had no plan for this game.</p>
        ) : (
          <p>
            The plan and the coach agree on <b className="mint">{shared} of {MINUTES} minutes</b>.
            {overtime && " The coach also had overtime to fill."}
          </p>
        )}
        {absent.length > 0 && (
          <>
            <h3>In the plan, but did not play</h3>
            <p>
              <b>{names(absent)}</b>. The plan gave {absent.length === 1 ? "him" : "them"} {absent.reduce((sum, r) => sum + r.planned, 0)} minutes. It was late news, or a choice of the coach.
            </p>
          </>
        )}
        {!noPlan && surprise.length > 0 && (
          <>
            <h3>Played, but not in the plan</h3>
            <p>
              <b>{names(surprise)}</b>, {Math.round(surprise.reduce((sum, r) => sum + r.real, 0))} minutes in total.
            </p>
          </>
        )}
        <p className="faint plan-small">The coach saw the game: fouls, injuries and the score. The plan did not. A difference is not a mistake.</p>
      </section>
      <section className="board" aria-labelledby="back-min-h">
        <header>
          <h2 id="back-min-h">The plan and the coach</h2>
          <span className="note">
            <i className="swatch" style={{ background: "var(--mint)" }} /> Played <i className="back-mark" /> Plan
          </span>
        </header>
        <div className="scroll" tabIndex={0} role="region" aria-label="Minutes of each player">
          <table className="table fold">
            <thead>
              <tr>
                <th>Player</th>
                <th>Minutes</th>
                <th className="r">Played</th>
                <th className="r">Plan</th>
                <th>Coach against plan</th>
                <th className="r">Points (expected)</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const gap = Math.round(r.real) - r.planned;
                return (
                  <tr key={r.id}>
                    <td className="name">
                      <span className="with-media">
                        <PlayerAvatar id={r.id} size={26} />
                        <Link to={`/season/player/${r.id}`}>{r.name}</Link>
                      </span>
                    </td>
                    <td>
                      <span className="back-bar" aria-hidden="true">
                        <i style={{ width: `${Math.min(100, (r.real / LARGEST) * 100)}%` }} />
                        {r.planned > 0 && <b style={{ left: `${(r.planned / LARGEST) * 100}%` }} />}
                      </span>
                    </td>
                    <td className="r num" data-label="Played">{Math.round(r.real)}</td>
                    <td className="r num" data-label="Plan">{r.planned}</td>
                    <td data-label="Coach against plan" className={Math.abs(gap) <= CLOSE ? "dim" : undefined}>
                      {Math.abs(gap) <= CLOSE ? "About the same" : `${Math.abs(gap)} ${gap > 0 ? "more" : "fewer"}`}
                    </td>
                    <td className="r num" data-label="Points (expected)">
                      {r.points === null ? "-" : r.points.toFixed(0)} <span className="dim">({r.expected === null ? "-" : r.expected.toFixed(0)})</span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
