import { useRef } from "react";
import { Link } from "react-router-dom";
import { MY_TEAM_ID, getHealth } from "../api";
import { SeasonRibbon } from "../components/charts";
import { TeamLogo } from "../components/Media";
import { Await, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, longDay } from "../lib/format";
import { DEMO_PLAYED, useReplay } from "../state/replay";

const MODEL_LABEL: Record<string, string> = {
  game_result: "Game result",
  availability: "Availability",
  player_minutes: "Player minutes",
  player_performance: "Player stats",
};

export function HomeView() {
  const { season, played, setPlayed, games, nextGame, lastGame, opponent } = useReplay();
  const health = useResource(getHealth, []);
  const confirm = useRef<HTMLDialogElement>(null);
  const wins = games.slice(0, played).filter((g) => g.team_score > g.opponent_score).length;
  const lastFive = games.slice(Math.max(0, played - 5), played);

  return (
    <div className="page">
      <section className="answer">
        <TeamLogo id={MY_TEAM_ID} size={64} label="Boston Celtics logo" />
        <div>
          <h1>
            {!games.length ? (
              <>{season.status === "loading" ? "Loading the Boston season" : "The Boston season is not available"}</>
            ) : nextGame ? (
              <>
                Replayed to game {played}. Next, Boston {nextGame.home ? "hosts" : "visits"} the{" "}
                <b className="with-media" style={{ display: "inline-flex", verticalAlign: "bottom" }}>
                  <TeamLogo id={nextGame.opponent_id} size={30} />
                  {opponent(nextGame.opponent_id).city} {opponent(nextGame.opponent_id).name}
                </b>{" "}
                on {longDay(nextGame.date)}.
              </>
            ) : (
              <>Boston season replayed to the end.</>
            )}
          </h1>
          <p className="sub">
            Record so far {wins}-{played - wins}. Everything after the <Term k="replay">replay point</Term> stays hidden, so every prediction and plan is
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

      <section className="board" aria-labelledby="replay-h">
        <header>
          <h2 id="replay-h">Replay point</h2>
          <span className="note">Click a game or move the slider. It survives a reload.</span>
          <div className="right">
            {played !== DEMO_PLAYED && (
              <button className="btn small" onClick={() => setPlayed(DEMO_PLAYED)}>
                Back to the demo point (before Miami)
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

      <div className="grid-3">
        <section className="board team-card" aria-labelledby="team-h">
          <header>
            <h2 id="team-h">Your team</h2>
          </header>
          <div className="team-hero">
            <TeamLogo id={MY_TEAM_ID} size={76} label="Boston Celtics logo" />
            <div>
              <div className="team-name">Boston Celtics</div>
              <div className="dim">Season 2025-26</div>
              <div className="team-record" aria-label={`${wins} wins and ${played - wins} losses after ${played} games`}>
                <span>
                  <b className="num mint">{wins}</b> {wins === 1 ? "win" : "wins"}
                </span>
                <span>
                  <b className="num red">{played - wins}</b> {played - wins === 1 ? "loss" : "losses"}
                </span>
                <span className="faint">after {played} games</span>
              </div>
            </div>
          </div>
          {lastFive.length > 0 && (
            <div className="team-row" aria-label="Last 5 games">
              <span className="faint">Last {lastFive.length}</span>
              <span className="team-form">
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
            </div>
          )}
          {nextGame && (
            <div className="team-row">
              <span className="faint">Next</span>
              <span className="with-media">
                {nextGame.home ? "vs" : "at"} <TeamLogo id={nextGame.opponent_id} size={20} /> {opponent(nextGame.opponent_id).city} {opponent(nextGame.opponent_id).name},{" "}
                {day(nextGame.date)}
              </span>
            </div>
          )}
          <label className="field" style={{ marginTop: 12 }}>
            Change team
            <select className="select" value="1610612738" onChange={() => undefined} aria-describedby="team-note">
              <option value="1610612738">Boston Celtics</option>
              <option disabled>Other teams are not in the prototype data</option>
            </select>
          </label>
          <p id="team-note" className="dim" style={{ marginTop: 10, fontSize: 14 }}>
            Season 2025-26. The demo uses Boston, the 6 February 2026 game against Miami: Nikola Vucevic plays his first game after
            the trade from Chicago, and Jayson Tatum is still out after his Achilles repair.
          </p>
        </section>

        <section className="board" aria-labelledby="svc-h">
          <header>
            <h2 id="svc-h">Services</h2>
            <span className="note">Add ?state=offline to see a stopped service</span>
          </header>
          <Await r={health} what="service status">
            {(h) => (
              <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 8 }}>
                {(
                  [
                    ["Backend", h.status !== "down"],
                    ["ML service", h.services?.ml ?? false],
                    ["Decisions service", h.services?.decisions ?? false],
                    ["Database", h.services?.database ?? false],
                  ] as const
                ).map(([name, up]) => (
                  <li key={name} style={{ display: "flex", justifyContent: "space-between" }}>
                    {name}
                    <span className={`badge ${up ? "ok" : "bad"}`}>{up ? "Online" : "Offline"}</span>
                  </li>
                ))}
              </ul>
            )}
          </Await>
        </section>

        <section className="board" aria-labelledby="mod-h">
          <header>
            <h2 id="mod-h">Models</h2>
            <Link to="/models" className="note">
              See the evidence
            </Link>
          </header>
          <Await r={health} what="model status">
            {(h) => (
              <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 8 }}>
                {Object.entries(h.models ?? {}).map(([name, ok]) => (
                  <li key={name} style={{ display: "flex", justifyContent: "space-between" }}>
                    {MODEL_LABEL[name] ?? name}
                    <span className={`badge ${ok ? "ok" : "bad"}`}>{ok ? "Trained" : "Not trained"}</span>
                  </li>
                ))}
              </ul>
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
