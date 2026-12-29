import { useRef } from "react";
import { Link } from "react-router-dom";
import { getHealth } from "../api";
import { SeasonRibbon } from "../components/charts";
import { TeamLogo } from "../components/Media";
import { Await, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, gameCount } from "../lib/format";
import { TEAM_COLORS } from "../lib/teams";
import { DEMO_PLAYED, useReplay } from "../state/replay";

const MODEL_LABEL: Record<string, string> = {
  game_result: "Game result",
  player_performance: "Player stats",
};

export function HomeView() {
  const { team, teams, setTeam, season, played, setPlayed, games, nextGame, lastGame, opponent } = useReplay();
  const health = useResource(getHealth, []);
  const confirm = useRef<HTMLDialogElement>(null);
  const past = games.slice(0, played);
  const wins = past.filter((g) => g.team_score > g.opponent_score).length;
  const losses = past.length - wins;
  const choices = Object.entries(teams).sort(([, a], [, b]) => `${a.city} ${a.name}`.localeCompare(`${b.city} ${b.name}`));
  const lastFive = games.slice(Math.max(0, played - 5), played);

  return (
    <div className="page">
      <section className="answer">
        <TeamLogo id={team.id} size={64} label={`${team.city} ${team.name} logo`} />
        <div>
          <h1>
            {!games.length ? (
              <>{season.status === "error" ? "The season is not available" : `Loading the ${team.name} season`}</>
            ) : nextGame ? (
              <>
                Replayed to game {played}. Next, {team.city} {nextGame.home ? "hosts" : "visits"} the{" "}
                <b className="with-media" style={{ display: "inline-flex", verticalAlign: "bottom" }}>
                  <TeamLogo id={nextGame.opponent_id} size={30} />
                  {opponent(nextGame.opponent_id).city} {opponent(nextGame.opponent_id).name}
                </b>{" "}
                on {day(nextGame.date)}.
              </>
            ) : (
              <>{team.city} season replayed to the end.</>
            )}
          </h1>
          <p className="sub">
            Record so far {wins}-{losses}. Everything after the <Term k="replay">replay point</Term> stays hidden, so every prediction and plan is
            scored against what really happened next.
          </p>
        </div>
        <div className="aside">
          <Link className="btn" to="/season">
            See the season
          </Link>
          <Link className="btn primary" to="/plan">
            Plan the next game
          </Link>
        </div>
      </section>

      <section className="board fill replay" aria-labelledby="replay-h">
        <header>
          <h2 id="replay-h">Replay point</h2>
          <span className="note">Click a game or move the slider. It survives a reload.</span>
          <div className="right">
            {played !== DEMO_PLAYED && (
              <button className="btn small" onClick={() => setPlayed(DEMO_PLAYED)}>
                Back to game {DEMO_PLAYED}
              </button>
            )}
            <button className="btn small" onClick={() => confirm.current?.showModal()} disabled={played === 0}>
              Restart season
            </button>
          </div>
        </header>
        <Await r={season} what="the season" isEmpty={(d) => d.games.length === 0}>
          {() => (
            <>
              <SeasonRibbon games={games} played={played} abbr={(id) => opponent(id).abbr} onPick={setPlayed} />
              <label className="field" style={{ marginTop: 8 }}>
                <span>
                  Games played: <b className="num" style={{ color: "var(--chalk)" }}>{played}</b> of {games.length}
                  {lastGame && <> (last: {day(lastGame.date)} {lastGame.home ? "vs" : "at"} {opponent(lastGame.opponent_id).abbr})</>}
                </span>
                <input type="range" min={0} max={games.length} value={played} onChange={(e) => setPlayed(Number(e.target.value))} aria-valuetext={`${played} games played`} />
              </label>
            </>
          )}
        </Await>
      </section>

      <div className="grid-2">
        <section className="board team-card" aria-labelledby="team-h" style={{ ["--team" as string]: TEAM_COLORS[team.id] }}>
          <header>
            <h2 id="team-h">Your team</h2>
            <label className="right dim">
              Change team
              <select className="select" value={team.id} onChange={(e) => setTeam(e.target.value)}>
                {choices.map(([id, t]) => (
                  <option key={id} value={id}>
                    {t.city} {t.name}
                  </option>
                ))}
              </select>
            </label>
          </header>
          <div className="team-hero">
            <TeamLogo id={team.id} size={56} label={`${team.city} ${team.name} logo`} />
            <div>
              <div className="team-name">
                {team.city} {team.name}
              </div>
              <div className="dim">Season 2025-26</div>
              <div className="team-record" aria-label={`${wins} wins and ${losses} losses after ${gameCount(past.length)}`}>
                <span>
                  <b className="num mint">{wins}</b> {wins === 1 ? "win" : "wins"}
                </span>
                <span>
                  <b className="num red">{losses}</b> {losses === 1 ? "loss" : "losses"}
                </span>
                <span className="faint">after {gameCount(past.length)}</span>
              </div>
            </div>
          </div>
          <div className="team-row">
            {lastFive.length > 0 && (
              <span className="team-form" aria-label="Last 5 games">
                <span className="faint">Last {lastFive.length}</span>
                {lastFive.map((g) => {
                  const won = g.team_score > g.opponent_score;
                  return (
                    <span
                      key={g.game_id}
                      className={`form-pill ${won ? "ok" : "bad"}`}
                      title={`${day(g.date)} ${g.home ? "vs" : "at"} ${opponent(g.opponent_id).name}, ${g.team_score}-${g.opponent_score}`}
                    >
                      <TeamLogo id={g.opponent_id} size={16} />
                      {won ? "W" : "L"}
                    </span>
                  );
                })}
              </span>
            )}
            {nextGame && (
              <span className="with-media">
                <span className="faint">Next</span> {nextGame.home ? "vs" : "at"} <TeamLogo id={nextGame.opponent_id} size={20} /> {opponent(nextGame.opponent_id).city}{" "}
                {opponent(nextGame.opponent_id).name}, {day(nextGame.date)}
              </span>
            )}
          </div>
        </section>

        <section className="board status-board" aria-label="Services and models">
          <Await r={health} what="service status">
            {(h) => (
              <div className="grid-2">
                <div>
                  <header>
                    <h2>Services</h2>
                  </header>
                  <ul className="status-list">
                    {(
                      [
                        ["Backend", h.status !== "down"],
                        ["ML service", h.services?.ml ?? false],
                        ["Decisions service", h.services?.decisions ?? false],
                        ["Database", h.services?.database ?? false],
                      ] as const
                    ).map(([name, up]) => (
                      <li key={name}>
                        {name}
                        <span className={`badge ${up ? "ok" : "bad"}`}>{up ? "Online" : "Offline"}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <header>
                    <h2>Models</h2>
                    <Link to="/models" className="note">
                      See the evidence
                    </Link>
                  </header>
                  <ul className="status-list">
                    {Object.entries(h.models ?? {}).map(([name, ok]) => (
                      <li key={name}>
                        {MODEL_LABEL[name] ?? name}
                        <span className={`badge ${ok ? "ok" : "bad"}`}>{ok ? "Trained" : "Not trained"}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </Await>
        </section>
      </div>

      <dialog ref={confirm} aria-labelledby="restart-h">
        <h2 id="restart-h">Restart the season?</h2>
        <p>The replay point goes back to game 0, before opening night. Your locks are cleared. You can move it forward again at any time.</p>
        <div className="actions">
          <button className="btn" onClick={() => confirm.current?.close()}>
            Keep game {played}
          </button>
          <button
            className="btn primary"
            onClick={() => {
              setPlayed(0);
              confirm.current?.close();
            }}
          >
            Restart season
          </button>
        </div>
      </dialog>
    </div>
  );
}
