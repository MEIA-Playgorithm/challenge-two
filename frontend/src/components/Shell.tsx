import { useEffect, useRef } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { MY_TEAM_ID, previewState } from "../api";
import { USE_MOCK } from "../config";
import { ErrorBoundary } from "./ErrorBoundary";
import { TeamLogo } from "./Media";
import { useReplay } from "../state/replay";
import { day } from "../lib/format";

// Game day: plan the next game and adjust it.
const STORY = [
  { to: "/plan", label: "Game plan" },
];
const OFFICE = [
  { to: "/season", label: "Season" },
  { to: "/predict", label: "Predictions" },
  { to: "/trades", label: "Trades" },
  { to: "/models", label: "Models" },
  { to: "/data", label: "Data" },
];

export function Logo({ size = 30 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <circle cx="16" cy="16" r="14.5" fill="none" stroke="var(--mint)" strokeWidth="1.8" />
      <path d="M1.5 16h29M16 1.5v29M6 5.8c5.8 6 5.8 14.4 0 20.4M26 5.8c-5.8 6-5.8 14.4 0 20.4" stroke="var(--mint)" strokeWidth="1.5" fill="none" />
    </svg>
  );
}

const TITLES: Record<string, string> = {
  "/": "Home",
  "/plan": "Game plan",
  ...Object.fromEntries(OFFICE.map((o) => [o.to, o.label])),
};

export function Shell() {
  const { played, nextGame, opponent, games } = useReplay();
  const total = games.length || 82;
  const wins = games.slice(0, played).filter((g) => g.team_score > g.opponent_score).length;
  const dialog = useRef<HTMLDialogElement>(null);
  const { search, pathname } = useLocation();
  const keep = search.includes("state=") ? search : ""; // keep ?state= while moving between views
  // A title per screen, and focus on its heading after a move, so a screen reader hears the new screen.
  const first = useRef(true);
  useEffect(() => {
    // The player page sets its own title with the name once it has loaded.
    const title = TITLES[pathname] ?? (pathname.startsWith("/season/player/") ? "Player" : "Not found");
    document.title = `${title} - Playgorithm`;
    if (first.current) {
      first.current = false;
      return;
    }
    const id = window.setTimeout(() => {
      const target = document.querySelector<HTMLElement>("main h1") ?? document.getElementById("main");
      if (!target) return;
      if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1"); // a heading takes focus only with a tabindex
      target.focus({ preventScroll: true });
    }, 50);
    return () => window.clearTimeout(id);
  }, [pathname]);
  const offline = previewState() === "offline";
  return (
    <div className="shell">
      <a href="#main" className="skip">
        Skip to content
      </a>
      <header className="header">
        <NavLink to={`/${keep}`} className="wordmark" aria-label="Playgorithm home">
          <Logo />
          <span>Playgorithm</span>
        </NavLink>
        <nav className="story" aria-label="Game day story">
          {STORY.map((s, i) => (
            <NavLink key={s.to} to={`${s.to}${keep}`}>
              <span className="step" aria-hidden="true">
                {i + 1}
              </span>
              {s.label}
            </NavLink>
          ))}
        </nav>
        <nav className="office" aria-label="Front office">
          {OFFICE.map((s) => (
            <NavLink key={s.to} to={`${s.to}${keep}`}>
              {s.label}
            </NavLink>
          ))}
        </nav>
        <details
          className="more"
          onKeyDown={(e) => {
            if (e.key !== "Escape") return;
            e.currentTarget.removeAttribute("open");
            e.currentTarget.querySelector("summary")?.focus();
          }}
        >
          <summary>More</summary>
          <nav aria-label="Front office">
            {OFFICE.map((s) => (
              <NavLink key={s.to} to={`${s.to}${keep}`} onClick={(e) => e.currentTarget.closest("details")?.removeAttribute("open")}>
                {s.label}
              </NavLink>
            ))}
          </nav>
        </details>
        <NavLink
          to={`/${keep}`}
          className="replay-chip"
          title="Change the replay point"
          aria-label={`Boston: ${wins} wins and ${played - wins} losses, ${played} of ${total} games played${
            nextGame ? `, next ${nextGame.home ? "against" : "at"} ${opponent(nextGame.opponent_id).name} on ${day(nextGame.date)}` : ""
          }. Change the replay point.`}
        >
          <span className="rc-part" aria-hidden="true">
            <TeamLogo id={MY_TEAM_ID} size={24} />
            <span className="rc-label">Record</span>
            <span className="rc-record num">
              <b className="mint">{wins}</b>
              <i className="rc-wl">W</i>
              <b className="red">{played - wins}</b>
              <i className="rc-wl">L</i>
            </span>
          </span>
          <span className="rc-part rc-games" aria-hidden="true">
            <span className="rc-label">Game</span>
            <span className="num">
              <b className="clock">{played}</b>
              <span className="faint">/{total}</span>
            </span>
            <span className="rc-progress">
              <span style={{ width: `${(played / total) * 100}%` }} />
            </span>
          </span>
          <span className="rc-part" aria-hidden="true">
            {!games.length ? (
              <span className="dim">Loading</span>
            ) : nextGame ? (
              <>
                <span className="rc-label">Next</span>
                <span className="dim">{nextGame.home ? "vs" : "at"}</span>
                <TeamLogo id={nextGame.opponent_id} size={22} />
                <b>{opponent(nextGame.opponent_id).abbr}</b>
                <small>{day(nextGame.date)}</small>
              </>
            ) : (
              <span className="dim">Season over</span>
            )}
          </span>
        </NavLink>
      </header>
      <main className="main" id="main" tabIndex={-1}>
        {offline && (
          <div className="notice" role="alert">
            The decisions service is offline: plans, substitutions and the next games cannot be solved. Predictions still load.
          </div>
        )}
        <ErrorBoundary key={pathname}>
          <Outlet />
        </ErrorBoundary>
      </main>
      {USE_MOCK && (
        <div className="mock-marker" role="note">
          <span className="tape" aria-hidden="true" />
          Prototype: predictions are mock data
          <button onClick={() => dialog.current?.showModal()}>What is real?</button>
        </div>
      )}
      <dialog ref={dialog} aria-labelledby="real-title">
        <h2 id="real-title">What is real in this prototype</h2>
        <p>
          <b className="mint">Real</b>, from data/csv/: the 2025-26 Boston schedule and results, rosters, box scores, trades
          seen in the box scores, and the official injury reports.
        </p>
        <p style={{ marginTop: 10 }}>
          <b className="ball">Invented</b>: every prediction, win chance, plan, substitution order, season simulation, model score
          and trade value. They follow the spec rules (240 minutes, up to 12 players, 2 G, 2 F, 1 C) so they are consistent, not
          right.
        </p>
        <div className="actions">
          <button className="btn primary" onClick={() => dialog.current?.close()}>
            Close
          </button>
        </div>
      </dialog>
    </div>
  );
}
