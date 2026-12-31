import { Link, useParams, useSearchParams } from "react-router-dom";
import { getBoxScore, getGamePlayers, getGameRead, type BoxScore, type GamePlayers, type GameRead, type PlanScore } from "../api";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { BackFrame } from "../components/Frame";
import { Await, Empty, Segmented, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, lastName, nameList, pct } from "../lib/format";
import { planKey, useReplay } from "../state/replay";
import { BoxScoreCard } from "./BoxScore";

const MINUTES = 240; // the minutes that a plan shares out
const CLOSE = 3; // up to this many minutes, the plan and the coach agree about a player
const BRIEF = 5; // under this, a player only closed a quarter or the game
const EVEN = 0.05; // a chance this close to a half names no favourite
const FORECAST = 5; // under this many points, a forecast was near enough
const LARGEST = 48; // the end of a bar of minutes

type Row = { id: string; name: string; planned: number; real: number; points: number | null; expected: number | null };

// Everybody who was in the plan or in the game, the most real minutes first.
function rowsOf(plan: PlanScore | undefined, box: BoxScore, roster: GamePlayers): Row[] {
  const planned = new Map(plan?.result.plan?.minutes.map((m) => [m.player_id, m.minutes] as const));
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

// A played game: the plan that you made for it, or else the plan of the app from what was known before it, next to what the coach did.
export function LookBackView() {
  const { gameId = "" } = useParams();
  const { team, games, played, opponent } = useReplay();
  const [params, setParams] = useSearchParams();
  const view = params.get("view") === "box" ? "box" : "plan";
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
          <p className="sub keep">
            {day(game.date)}, {game.home ? "at home" : "away"}
            {game.overtime ? ", after overtime" : ""}.
          </p>
        </div>
        <div className="aside">
          <Segmented
            label="Show"
            value={view}
            onChange={(v) => setParams(v === "box" ? { view: "box" } : {}, { replace: true })}
            options={[
              { value: "plan", label: "Plan and coach" },
              { value: "box", label: "Box score" },
            ]}
          />
          {earlier && (
            <Link className="btn" to={`/season/game/${earlier.game_id}${view === "box" ? "?view=box" : ""}`}>
              Game before
            </Link>
          )}
          {later && (
            <Link className="btn" to={`/season/game/${later.game_id}${view === "box" ? "?view=box" : ""}`}>
              Game after
            </Link>
          )}
        </div>
      </section>
      {view === "box" ? <BoxScoreCard key={gameId} gameId={gameId} oppId={game.opponent_id} /> : <LookBack key={gameId} gameId={gameId} won={won} overtime={game.overtime} />}
    </div>
  );
}

function LookBack({ gameId, won, overtime }: { gameId: string; won: boolean; overtime: boolean }) {
  const { team, ownPlans } = useReplay();
  const mine = ownPlans[planKey(team.id, gameId)];
  const r = useResource(async () => {
    const [read, box, roster] = await Promise.all([getGameRead(team.id, gameId), getBoxScore(team.id, gameId), getGamePlayers(team.id, gameId)]);
    return { read, box, roster };
  }, [team.id, gameId]);
  return (
    <Await r={r} what="the plan and the real game" frame={<BackFrame />}>
      {(d) => {
        const plan = mine?.result.plan ? mine : d.read.options[0]?.score;
        return <Compared rows={rowsOf(plan, d.box, d.roster)} read={d.read} mine={plan === mine ? mine : undefined} noPlan={!plan?.result.plan} won={won} overtime={overtime} />;
      }}
    </Await>
  );
}

function Compared({ rows, read, mine, noPlan, won, overtime }: { rows: Row[]; read: GameRead; mine: PlanScore | undefined; noPlan: boolean; won: boolean; overtime: boolean }) {
  const { team } = useReplay();
  const usual = read.win.win_probability;
  const chance = mine?.win_probability ?? usual;
  const level = Math.abs(chance - 0.5) <= EVEN;
  const right = chance > 0.5 === won;
  const shared = Math.round(rows.reduce((sum, r) => sum + Math.min(r.planned, r.real), 0));
  const absent = rows.filter((r) => r.planned > 0 && r.real === 0);
  const surprise = rows.filter((r) => r.planned === 0 && r.real >= BRIEF);
  // The largest differences, 1 each way: they say more than the total.
  const scored = rows.filter((r) => r.points !== null && r.expected !== null).map((r) => ({ name: lastName(r.name), by: Math.round(r.points!) - Math.round(r.expected!) }));
  const over = scored.filter((x) => x.by >= FORECAST).sort((a, b) => b.by - a.by)[0];
  const under = scored.filter((x) => x.by <= -FORECAST).sort((a, b) => a.by - b.by)[0];
  const both = rows.filter((r) => r.planned > 0 && r.real > 0).map((r) => ({ name: lastName(r.name), by: Math.round(r.real) - r.planned }));
  const more = both.filter((x) => x.by > CLOSE).sort((a, b) => b.by - a.by)[0];
  const fewer = both.filter((x) => x.by < -CLOSE).sort((a, b) => a.by - b.by)[0];
  const names = (list: Row[]) => nameList(list.map((r) => lastName(r.name)));
  return (
    <div className="back-grid fill">
      <section className="board" aria-labelledby="back-h">
        <header>
          <h2 id="back-h">What we can learn</h2>
        </header>
        <h3>The winner</h3>
        <p>
          {mine?.win_probability ? (
            <>
              Your plan gave {team.city} <b>{pct(chance)}</b>, and the usual minutes <Src k="win">{pct(usual)}</Src>.
            </>
          ) : (
            <>
              The app gave {team.city} <Src k="win">{pct(chance)}</Src>.
            </>
          )}{" "}
          {level ? "That is an even game." : right ? "The favourite won." : "The underdog won."}
        </p>
        <h3>The minutes</h3>
        {noPlan ? (
          <p>The app had no plan for this game.</p>
        ) : (
          <p>
            {mine ? "Your plan" : "The plan"} and the coach agree on <b className="us">{shared} of {MINUTES} minutes</b>.
            {overtime && " The coach also had overtime to fill."}
            {more && (
              <>
                {" "}
                <b>{more.name}</b> played {more.by} more than planned{fewer ? "" : "."}
              </>
            )}
            {fewer && (
              <>
                {more ? ", and " : " "}
                <b>{fewer.name}</b> {more ? "" : "played "}{-fewer.by} fewer{more ? "" : " than planned"}.
              </>
            )}
          </p>
        )}
        {(over || under) && (
          <>
            <h3>The points</h3>
            <p>
              {over && (
                <>
                  <b>{over.name}</b> scored {over.by} more than the app expected{under ? ", and " : "."}
                </>
              )}
              {under && (
                <>
                  <b>{under.name}</b> {over ? "" : "scored "}{-under.by} fewer{over ? "" : " than the app expected"}.
                </>
              )}
            </p>
          </>
        )}
        {absent.length > 0 && (
          <>
            <h3>In the plan, but did not play</h3>
            <p>
              <b>{names(absent)}</b>. {mine ? "You" : "The plan"} gave {absent.length === 1 ? "him" : "them"} {absent.reduce((sum, r) => sum + r.planned, 0)} minutes.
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
        <p className="faint plan-small">The plan knew only the news of the day before. The coach saw the fouls, the injuries and the score. A difference is not a mistake.</p>
      </section>
      <section className="board" aria-labelledby="back-min-h">
        <header>
          <h2 id="back-min-h">{mine ? "Your plan" : "The plan"} and the coach</h2>
          <span className="back-key">
            <i className="swatch" style={{ background: "var(--us)" }} /> Played <i className="back-mark" /> Plan
          </span>
        </header>
        <div className="scroll" tabIndex={0} role="region" aria-label="Minutes of each player">
          <table className="table fold">
            <thead>
              <tr>
                <th>Player</th>
                <th>Minutes</th>
                <th className="r">Played</th>
                <th className="r">{mine ? "Your plan" : "Plan"}</th>
                <th>Coach against plan</th>
                <th className="r">Points</th>
                <th className="r">Expected</th>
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
                    <td className="r num" data-label={mine ? "Your plan" : "Plan"}>{r.planned}</td>
                    <td data-label="Coach against plan" className={Math.abs(gap) <= CLOSE ? "dim" : undefined}>
                      {Math.abs(gap) <= CLOSE ? "About the same" : `${Math.abs(gap)} ${gap > 0 ? "more" : "fewer"}`}
                    </td>
                    <td className="r num" data-label="Points">{r.points === null ? "-" : r.points.toFixed(0)}</td>
                    <td className="r num dim" data-label="Expected points">{r.expected === null ? "-" : r.expected.toFixed(0)}</td>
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
