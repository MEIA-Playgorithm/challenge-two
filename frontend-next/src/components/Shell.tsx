import { useEffect, useRef } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { previewState } from "../api";
import { useReplay } from "../state/replay";
import { day } from "../lib/format";

// Game day: plan the next game, adjust it, watch it play by play and review it.
const STORY = [
  { to: "/plan", label: "Game plan" },
  { to: "/game", label: "Game" },
  { to: "/review", label: "Review" },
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
  "/game": "Game",
  "/review": "Review",
  ...Object.fromEntries(OFFICE.map((o) => [o.to, o.label])),
};

export function Shell() {
  const { played, nextGame, opponent, games, liveGame } = useReplay();
  const dialog = useRef<HTMLDialogElement>(null);
  const { search, pathname } = useLocation();
  const keep = search.includes("state=") ? search : ""; // keep ?state= while moving between views
  // A title per screen, and focus on its heading after a move, so a screen reader hears the new screen.
  const first = useRef(true);
  useEffect(() => {
    document.title = `${TITLES[pathname] ?? "Not found"} - Playgorithm`;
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
  const live = liveGame ? opponent(liveGame.opponent_id) : null;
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
        <NavLink to={live ? `/game${keep}` : `/${keep}`} className={`replay-chip${live ? " live" : ""}`} title={live ? "Back to the game in progress" : "Change the replay point"}>
          <span className="clock num" aria-label={`${played} games played`}>
            {played}/{games.length || 82}
          </span>
          <span>
            {!games.length ? (
              "Loading"
            ) : live && liveGame ? (
              <>
                Live: {liveGame.home ? "vs" : "at"} {live.city}
              </>
            ) : nextGame ? (
              <>
                Next: {nextGame.home ? "vs" : "at"} {opponent(nextGame.opponent_id).name} <small>{day(nextGame.date)}</small>
              </>
            ) : (
              "Season over"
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
        <Outlet />
      </main>
      <div className="mock-marker" role="note">
        <span className="tape" aria-hidden="true" />
        Prototype: predictions are mock data
        <button onClick={() => dialog.current?.showModal()}>What is real?</button>
      </div>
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
