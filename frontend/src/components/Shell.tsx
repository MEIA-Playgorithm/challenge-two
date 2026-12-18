import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { MY_TEAM_ID, previewState, type SeasonGame } from "../api";
import { USE_MOCK } from "../config";
import { ErrorBoundary } from "./ErrorBoundary";
import { TeamLogo } from "./Media";
import { ScheduleCalendar } from "./ScheduleCalendar";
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
      <Scorebar keep={keep} />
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

// The strip of scores above the header, like the scoreboard of a league site. It fills the width: the next 3 games
// when the season has them, and as many results before them as fit. Results after the replay point stay hidden.
const CARD = 132; // the smallest width of a game card, in pixels

function Scorebar({ keep }: { keep: string }) {
  const { games, played, opponent } = useReplay();
  const list = useRef<HTMLOListElement>(null);
  const calendar = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const [fit, setFit] = useState(8);
  useEffect(() => {
    const el = list.current;
    if (!el) return;
    const measure = () => setFit(Math.max(1, Math.floor(el.clientWidth / CARD)));
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [games.length]);
  if (!games.length) return <div className="scorebar" aria-hidden="true" />;
  const ahead = Math.min(3, games.length - played);
  const from = Math.max(0, Math.min(played - (fit - ahead), games.length - fit));
  const shown = games.slice(from, from + fit);
  const close = () => {
    calendar.current?.close();
    setOpen(false);
  };
  return (
    <nav className="scorebar" aria-label="Boston scores">
      <span className="sb-title">
        <TeamLogo id={MY_TEAM_ID} size={20} />
        <span>
          <b>Celtics</b>
          <small>2025-26</small>
        </span>
      </span>
      <ol className="sb-games" ref={list}>
        {shown.map((g) => {
          const index = games.indexOf(g);
          const done = index < played;
          const next = index === played;
          const won = g.team_score > g.opponent_score;
          const us = { id: MY_TEAM_ID, abbr: opponent(MY_TEAM_ID).abbr, score: g.team_score, win: won };
          const them = { id: g.opponent_id, abbr: opponent(g.opponent_id).abbr, score: g.opponent_score, win: !won };
          const rows = g.home ? [them, us] : [us, them]; // the away team on top, as on a scoreboard
          return (
            <li key={g.game_id} className={`sb-game${next ? " next" : ""}${done ? " done" : ""}`}>
              <NavLink to={next ? `/plan${keep}` : `/season${keep}`} aria-label={scoreLabel(g, done, next, opponent(g.opponent_id).name)}>
                <span className="sb-status">
                  {done ? (
                    <>
                      <b className={won ? "mint" : "red"}>{won ? "W" : "L"}</b> Final{g.overtime ? "/OT" : ""}
                    </>
                  ) : next ? (
                    <>
                      <b className="mint">Next</b> {day(g.date, false)}
                      {g.tip ? ` · ${g.tip} ET` : ""}
                    </>
                  ) : (
                    <>{day(g.date)}</>
                  )}
                </span>
                {rows.map((t) => (
                  <span key={t.id} className={`sb-team${done && !t.win ? " lost" : ""}`}>
                    <TeamLogo id={t.id} size={18} />
                    <span className="sb-abbr">{t.abbr}</span>
                    <span className="sb-score num">{done ? t.score : ""}</span>
                  </span>
                ))}
              </NavLink>
            </li>
          );
        })}
      </ol>
      <button
        className="sb-more"
        aria-haspopup="dialog"
        onClick={() => {
          setOpen(true);
          calendar.current?.showModal();
        }}
      >
        <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true">
          <rect x="2" y="3" width="12" height="11" rx="2" fill="none" stroke="currentColor" strokeWidth="1.6" />
          <path d="M2 6.5h12M5.5 1.5v3M10.5 1.5v3" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
        See calendar
      </button>
      <dialog ref={calendar} className="cal-dialog" aria-labelledby="cal-title" onClose={() => setOpen(false)}>
        {open && <ScheduleCalendar onClose={close} keep={keep} />}
      </dialog>
    </nav>
  );
}

function scoreLabel(g: SeasonGame, done: boolean, next: boolean, name: string) {
  const where = g.home ? `against ${name}` : `at ${name}`;
  if (done) return `${day(g.date)}, ${where}: ${g.team_score > g.opponent_score ? "won" : "lost"} ${g.team_score} to ${g.opponent_score}`;
  return `${next ? "Next game" : "Coming up"}, ${day(g.date)}, ${where}`;
}
