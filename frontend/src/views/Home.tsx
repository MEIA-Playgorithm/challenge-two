import { useState } from "react";
import { Link } from "react-router-dom";
import { getGamePlayers, getHealth, getWinChance, type Health, type SeasonGame } from "../api";
import { SeasonRibbon, WinBar } from "../components/charts";
import { DayButtons, useDayChange, useOwnPlan } from "../components/DayChange";
import { TeamLogo } from "../components/Media";
import { Missing } from "../components/Missing";
import { Reasons } from "../components/Reasons";
import { Await, Empty } from "../components/ui";
import { useResource, type Resource } from "../hooks/useResource";
import { day, gameCount } from "../lib/format";
import { MODEL_LABEL } from "../lib/models";
import { chanceWords, timesInTen } from "../lib/reasons";
import { DEMO_PLAYED, useReplay } from "../state/replay";

const isWin = (g: SeasonGame) => g.team_score > g.opponent_score;
const record = (gs: SeasonGame[]) => `${gs.filter(isWin).length}-${gs.length - gs.filter(isWin).length}`;

export function HomeView() {
  const { season, games, nextGame } = useReplay();
  return (
    <div className="page">
      {nextGame ? <NextGame key={nextGame.game_id} game={nextGame} /> : <NoGame />}
      {games.length > 0 ? <SeasonDay /> : <Await r={season} what="the season of your team" isEmpty={() => true} empty={<Empty title="No games in this season">Check the data with the Data page.</Empty>}>{() => null}</Await>}
      {season.status !== "error" && <Status />}
    </div>
  );
}

function NoGame() {
  const { team, games, season } = useReplay();
  return (
    <section className="answer">
      <div>
        <h1>
          {games.length ? `The ${team.city} season is over: ${record(games)}.` : season.status === "error" ? "The season is not available" : "Loading your team"}
        </h1>
        {games.length > 0 && <p className="sub">Choose an earlier day below to plan a game.</p>}
      </div>
    </section>
  );
}

// What the coach needs today: the next game, who is missing, the form, and what to do.
function NextGame({ game }: { game: SeasonGame }) {
  const { team, opponent } = useReplay();
  const opp = opponent(game.opponent_id);
  const win = useResource(() => getWinChance(team.id, game.game_id), [team.id, game.game_id]);
  const ours = useResource(() => getGamePlayers(team.id, game.game_id), [team.id, game.game_id]);
  const theirs = useResource(() => getGamePlayers(game.opponent_id, game.game_id), [game.opponent_id, game.game_id]);
  const p = win.data?.win_probability;
  return (
    <>
      <section className="answer">
        <TeamLogo id={game.opponent_id} size={56} label={`${opp.city} ${opp.name} logo`} />
        <div>
          <h1>
            {team.city} {game.home ? "hosts" : "visits"} the {opp.city} {opp.name} on {day(game.date)}
            {p === undefined ? "." : <>, and is <b className={p < 0.5 ? "ball" : undefined}>{chanceWords(p)}</b>.</>}
          </h1>
          <p className="sub">
            {p !== undefined && `${team.city} wins a game like this ${timesInTen(p)}. `}
            {game.home ? "Home game" : "Away game"}
            {game.tip ? `, ${game.tip} US Eastern.` : "."}
          </p>
        </div>
        <div className="aside">
          <Link className="btn primary" to="/plan">
            Plan this game
          </Link>
        </div>
      </section>

      <div className="office-today">
        <section className="board" aria-labelledby="chance-h">
          <header>
            <h2 id="chance-h">Win chance</h2>
            <Link className="note right" to="/predict">
              All the reasons
            </Link>
          </header>
          <Await r={win} what="the win chance">
            {(w) => (
              <>
                <WinBar p={w.win_probability} us={team.city} them={opp.city} usId={team.id} themId={game.opponent_id} />
                <Reasons w={w} us={team.city} them={opp.city} most={1} />
              </>
            )}
          </Await>
        </section>
        <section className="board" aria-labelledby="missing-h">
          <header>
            <h2 id="missing-h">Who is missing</h2>
          </header>
          <div className="office-pair">
            <div>
              <h3>{team.name}</h3>
              <Await r={ours} what="your players">
                {(d) => <Missing players={d.players} linked most={3} />}
              </Await>
            </div>
            <div>
              <h3>{opp.name}</h3>
              <Await r={theirs} what="their players">
                {(d) => <Missing players={d.players} most={3} />}
              </Await>
            </div>
          </div>
        </section>
        <Form game={game} />
      </div>

      <nav className="office-steps" aria-label="What to do next">
        <Link to="/plan?tab=matchup">
          <b>See the opponent</b>
          <span>Where {opp.city} is strong and weak</span>
        </Link>
        <Link to="/plan?tab=rotation">
          <b>Set starters and minutes</b>
          <span>Who starts, who rests, how long</span>
        </Link>
        <Link to="/plan?tab=horizon">
          <b>Look at the next games</b>
          <span>When to push and when to save legs</span>
        </Link>
        <Link to="/sheet">
          <b>Print the game sheet</b>
          <span>1 page for the bench</span>
        </Link>
      </nav>
    </>
  );
}

function Form({ game }: { game: SeasonGame }) {
  const { games, played, opponent } = useReplay();
  const past = games.slice(0, played);
  const lastFive = past.slice(-5);
  const place = past.filter((g) => g.home === game.home);
  const met = past.filter((g) => g.opponent_id === game.opponent_id);
  return (
    <section className="board" aria-labelledby="form-h">
      <header>
        <h2 id="form-h">Your form</h2>
        <Link className="note right" to="/season">
          The season
        </Link>
      </header>
      {past.length === 0 ? (
        <p className="dim">No game played yet.</p>
      ) : (
        <>
          <span className="team-form" role="group" aria-label={`Last ${gameCount(lastFive.length)}, the latest on the right`}>
            {lastFive.map((g) => (
              <span
                key={g.game_id}
                className={`form-pill ${isWin(g) ? "ok" : "bad"}`}
                title={`${day(g.date)} ${g.home ? "vs" : "at"} ${opponent(g.opponent_id).name}, ${g.team_score}-${g.opponent_score}`}
              >
                <TeamLogo id={g.opponent_id} size={16} />
                {isWin(g) ? "W" : "L"}
              </span>
            ))}
          </span>
          <dl className="office-facts">
            <dt>Season</dt>
            <dd className="num">{record(past)}</dd>
            <dt>Last {Math.min(10, past.length)}</dt>
            <dd className="num">{record(past.slice(-10))}</dd>
            <dt>{game.home ? "At home" : "Away"}</dt>
            <dd className="num">{place.length ? record(place) : "none yet"}</dd>
            <dt>Against the {opponent(game.opponent_id).name}</dt>
            <dd className="num">{met.length ? record(met) : "none yet"}</dd>
          </dl>
        </>
      )}
    </section>
  );
}

// The team and the day of the season. Both change every page, so a change waits for a yes.
function SeasonDay() {
  const { team, teams, setTeam, played, games, opponent } = useReplay();
  const { asked, ask, cancel } = useDayChange();
  const own = useOwnPlan();
  const [newTeam, setNewTeam] = useState<string | null>(null);
  const choices = Object.entries(teams).sort(([, a], [, b]) => `${a.city} ${a.name}`.localeCompare(`${b.city} ${b.name}`));
  const at = asked ?? played;
  const next = games[at];
  const demo = games[DEMO_PLAYED];
  return (
    <section className="board fill replay" aria-labelledby="day-h">
      <header>
        <h2 id="day-h">Team and day</h2>
        <span className="note">Choose a day of the season. The app only knows what was known on that day.</span>
        <label className="right dim">
          Team
          <select
            className="select"
            value={team.id}
            onChange={(e) => {
              cancel();
              if (own) setNewTeam(e.target.value);
              else setTeam(e.target.value);
            }}
          >
            {choices.map(([id, t]) => (
              <option key={id} value={id}>
                {t.city} {t.name}
              </option>
            ))}
          </select>
        </label>
      </header>
      <SeasonRibbon games={games} played={played} abbr={(id) => opponent(id).abbr} onPick={(n) => ask(n > played ? n - 1 : n)} />
      {newTeam ? (
        <div className="office-ask" role="status">
          <p>
            <b>
              Change to the {teams[newTeam]?.city} {teams[newTeam]?.name}?
            </b>{" "}
            <span className="office-warn">The game plan you changed will be cleared.</span>
          </p>
          <button
            className="btn small primary"
            onClick={() => {
              setTeam(newTeam);
              setNewTeam(null);
            }}
          >
            Change team
          </button>
          <button className="btn small" onClick={() => setNewTeam(null)}>
            Stay with the {team.name}
          </button>
        </div>
      ) : (
        <div className="office-day">
          <label className="field">
            <span>
              {asked !== null && <b className="mint">Go to this day? </b>}
              {next ? (
                <>
                  Next game: <b>{day(next.date)}</b> {next.home ? "against" : "at"} the {opponent(next.opponent_id).name}
                </>
              ) : (
                <b>End of the season</b>
              )}
              , {at} of {games.length} games played.{asked !== null && own && <span className="office-warn"> The game plan you changed will be cleared.</span>}
            </span>
            <input type="range" min={0} max={games.length} value={at} onChange={(e) => ask(Number(e.target.value))} aria-valuetext={next ? `Next game ${day(next.date)}, ${at} games played` : "End of the season"} />
          </label>
          {/* The same width with and without the question, so the slider does not move under the finger. */}
          <div className="office-day-buttons">
            {asked !== null ? (
              <DayButtons asked={asked} cancel={cancel} />
            ) : (
              <>
                {played !== 0 && (
                  <button className="btn small" onClick={() => ask(0)}>
                    Start of the season
                  </button>
                )}
                {demo && played !== DEMO_PLAYED && (
                  <button className="btn small" onClick={() => ask(DEMO_PLAYED)}>
                    Back to {day(demo.date, false)}
                  </button>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </section>
  );
}

const parts = (h: Health): { name: string; ok: boolean; breaks: string }[] => [
  { name: "Predictions", ok: h.services?.ml ?? false, breaks: "win chances and player predictions" },
  { name: "Plans", ok: h.services?.decisions ?? false, breaks: "game plans, substitutions and trades" },
  { name: "Data", ok: h.services?.database ?? false, breaks: "every page" },
  ...Object.entries(h.models ?? {}).map(([name, ok]) => ({ name: `Model: ${MODEL_LABEL[name] ?? name}`, ok, breaks: "the pages that use this model" })),
];

// 1 quiet line when all works. The list opens by itself when something is wrong.
function Status() {
  const health: Resource<Health> = useResource(getHealth, []);
  if (health.status === "error")
    return (
      <p className="notice" role="alert">
        The app cannot reach its server, so no page can load new data.
        <button className="btn small" onClick={health.retry}>
          Try again
        </button>
      </p>
    );
  if (!health.data) return <p className="office-status faint">Checking the systems.</p>;
  const all = parts(health.data);
  const broken = all.filter((x) => !x.ok);
  return (
    <details className="office-status" open={broken.length > 0}>
      <summary>
        <span className={`badge ${broken.length ? "bad" : "ok"}`}>{broken.length ? "Something is not working" : "All systems ready"}</span>
      </summary>
      <ul>
        {all.map((x) => (
          <li key={x.name}>
            {x.name} <span className={x.ok ? "mint" : "red"}>{x.ok ? "ready" : `not ready: this affects ${x.breaks}`}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}
