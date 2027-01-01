import { Link } from "react-router-dom";
import { getGamePlayers, getPredictionErrors, getWinChance, type GamePlayers, type SeasonGame, type WinChance } from "../api";
import { Faces } from "../components/Faces";
import { FullCourt } from "../components/CourtLines";
import { Gauge } from "../components/Gauge";
import { MarginCurve } from "../components/MarginCurve";
import { SeasonRoad } from "../components/SeasonRoad";
import { TeamLogo } from "../components/Media";
import { Status } from "../components/Status";
import { OutFrame, PageFrame, TipOffFrame, WhyFrame } from "../components/Frame";
import { Await, Empty, Loading } from "../components/ui";
import { usePlanInUse } from "../hooks/usePlanInUse";
import { withChoices } from "../lib/plans";
import { useResource } from "../hooks/useResource";
import { day } from "../lib/format";
import { SMALL_PUSH, reasonsOf, shortReasonOf } from "../lib/reasons";
import { isWin, record, streak, streakWords, stretchOf } from "../lib/stretch";
import { useReplay } from "../state/replay";

export function HomeView() {
  const { team, season, games, nextGame } = useReplay();
  if (season.status === "loading" && !games.length)
    return (
      <div className="page">
        <Loading what="the season of your team" elapsed={season.elapsed} frame={<PageFrame />} />
      </div>
    );
  return (
    <div className="page">
      {nextGame ? <NextGame key={`${team.id} ${nextGame.game_id}`} game={nextGame} /> : <NoGame />}
      {games.length > 0 ? (
        <SeasonRoad />
      ) : (
        <Await r={season} what="the season of your team" isEmpty={() => true} empty={<Empty title="No games in this season">Check the data with the Data page.</Empty>}>
          {() => null}
        </Await>
      )}
      {season.status !== "error" && <Status onlyBroken />}
    </div>
  );
}

function NoGame() {
  const { games, season } = useReplay();
  if (games.length) return <SeasonEnd />;
  return (
    <section className="answer">
      <div>
        <h1>{season.status === "error" ? "The season is not available" : "Loading your team"}</h1>
      </div>
    </section>
  );
}

// The end of the season: the record, and how close the app was to it.
function SeasonEnd() {
  const { team, games, opponent } = useReplay();
  const errors = useResource(() => getPredictionErrors(team.id), [team.id]);
  const s = stretchOf(games, errors.data?.games ?? null);
  const wins = games.filter(isWin).length;
  const line = (g: SeasonGame) => `${g.team_score}-${g.opponent_score} ${g.home ? "against" : "at"} ${opponent(g.opponent_id).name}`;
  return (
    <section className="board season-end" aria-labelledby="end-h">
      <TeamLogo id={team.id} size={190} />
      <div>
        <h1 id="end-h">The {team.city} season is over</h1>
        <b className="num">{record(games)}</b>
      </div>
      <dl className="run-facts">
        {s.best && (
          <>
            <dt>Best win</dt>
            <dd>{line(s.best)}</dd>
          </>
        )}
        {s.worst && (
          <>
            <dt>Worst loss</dt>
            <dd>{line(s.worst)}</dd>
          </>
        )}
        {s.said && (
          <>
            <dt>The app</dt>
            <dd>
              Right in {s.said.right} of {s.said.of} games. It expected {s.said.expected.toFixed(1)} wins, and the team won {wins}.
            </dd>
          </>
        )}
      </dl>
      <Link className="btn primary big" to="/season">
        See the season
      </Link>
    </section>
  );
}

// What the coach needs today: the next game, what decides it, who is missing, and what to do.
function NextGame({ game }: { game: SeasonGame }) {
  const { team, games, played, opponent } = useReplay();
  const opp = opponent(game.opponent_id);
  const past = games.slice(0, played);
  const place = past.filter((g) => g.home === game.home);
  const met = past.filter((g) => g.opponent_id === game.opponent_id);
  const run = streakWords(streak(past));
  const win = useResource(() => getWinChance(team.id, game.game_id), [team.id, game.game_id]);
  const ours = useResource(() => getGamePlayers(team.id, game.game_id), [team.id, game.game_id]);
  const theirs = useResource(() => getGamePlayers(game.opponent_id, game.game_id), [game.opponent_id, game.game_id]);
  // The plan in use counts here too, so Home and the Game plan never show 2 different answers.
  const plan = usePlanInUse(game.game_id);
  const own = plan.own;
  // The plan takes some seconds the first time. Until then the answer is the one with the usual minutes.
  const p = plan.score?.win_probability ?? win.data?.win_probability;
  const margin = win.data ? win.data.margin + (plan.score?.margin_change ?? 0) : 0;
  const out = (d: GamePlayers | null, name: string, theirs = false) =>
    !d ? <OutFrame name={name} /> : (
    <div className={theirs ? "out-row theirs" : "out-row"}>
      <h3>{name}</h3>
      <Faces players={d.players} />
    </div>
  );
  return (
    <div className="bento">
      <section className="board hero" aria-labelledby="hero-h">
        {/* The card is the court, seen from above and to scale: our end on the left, theirs on the right. On a phone it stands upright. */}
        <FullCourt className="hero-court" />
        <FullCourt className="hero-court upright" upright />
        <div className="hero-side">
          <TeamLogo id={team.id} size={132} />
          <h2>{team.name}</h2>
          <p>
            {place.length > 0 && <span className="num">{record(place)} </span>}
            {place.length > 0 ? (game.home ? "at home" : "away") : game.home ? "Home" : "Away"}
            {run && <small>{run}</small>}
          </p>
        </div>
        <div className="hero-mid">
          <h1 id="hero-h">
            {team.city} {game.home ? "vs" : "at"} {opp.city}
          </h1>
          <p>
            {day(game.date)}
            {game.tip ? `, ${game.tip} ET` : ""}
          </p>
          <Await r={win} what="the win chance" frame={<TipOffFrame />}>
            {(w) => p === undefined ? <TipOffFrame /> : (
              <>
                <Gauge p={p} src={plan.score ? "winPlan" : "win"} us={team.city} them={opp.city} usId={team.id} themId={game.opponent_id} size={460} />
                <p className={plan.loading ? "hero-own waiting" : "hero-own"} title={plan.loading ? "The app is making a plan" : undefined}>With {plan.score ? plan.words : "the usual minutes"}</p>
                <MarginCurve margin={margin} sigma={w.sigma} us={team.name} them={opp.name} />
              </>
            )}
          </Await>
          <Link className={own ? "btn big" : "btn primary big"} to="/plan?tab=rotation">
            {own ? "Change the plan" : "Plan this game"}
          </Link>
        </div>
        <div className="hero-side">
          <TeamLogo id={game.opponent_id} size={132} />
          <h2>{opp.name}</h2>
          <p>{met.length > 0 ? <><span className="num">{record(met)}</span> against them</> : "First meeting"}</p>
        </div>
      </section>
      <section className="board decide-card" aria-labelledby="why-h">
        <header>
          <h2 id="why-h">What decides it</h2>
          <Link className="note right" to="/predict">
            All the reasons
          </Link>
        </header>
        <Await r={win} what="the reasons" frame={<WhyFrame />}>
          {(w) => <Decides w={w} us={{ id: team.id, city: team.city }} them={{ id: game.opponent_id, city: opp.city }} />}
        </Await>
      </section>
      <section className="board out-card" aria-labelledby="missing-h">
        <header>
          <h2 id="missing-h">Out or in doubt</h2>
        </header>
        {out(ours.data && { ...ours.data, players: withChoices(ours.data.players, plan.locks) }, team.name)}
        {out(theirs.data, opp.name, true)}
      </section>
    </div>
  );
}

type Side = { id: string; city: string };

// The largest reasons of the win chance. The logo is the team that each one helps.
function Decides({ w, us, them }: { w: WinChance; us: Side; them: Side }) {
  const rows = reasonsOf(w, us.city, them.city)
    .filter((r) => Math.abs(r.points) >= SMALL_PUSH)
    .slice(0, 3);
  if (!rows.length) return <p className="dim">Nothing stands out. The 2 teams are level.</p>;
  return (
    <ul className="decides">
      {rows.map((r) => {
        const side = r.points > 0 ? us : them;
        return (
          <li key={r.text}>
            <TeamLogo id={side.id} size={30} />
            <span title={r.text}>{shortReasonOf(r)}</span>
            <b className="num" title={`${Math.abs(r.points).toFixed(1)} points of the margin, for ${side.city}`}>
              +{Math.abs(r.points).toFixed(1)} <small>pts</small>
              <span className="sr-only"> for {side.city}</span>
            </b>
          </li>
        );
      })}
    </ul>
  );
}
