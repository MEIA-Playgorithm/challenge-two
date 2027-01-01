import { type SeasonGame } from "../api";
import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { ErrorBoundary } from "./ErrorBoundary";
import { TeamLogo } from "./Media";
import { WinLoss } from "./ui";
import { TeamSwitcher } from "./TeamSwitcher";
import { PlayControl } from "./PlayControl";
import { PlayStage } from "./PlayStage";
import { ScheduleCalendar } from "./ScheduleCalendar";
import { EntranceProvider, useTeamSwitch } from "../state/entrance";
import { useReplay } from "../state/replay";
import { day } from "../lib/format";
import { gameColors } from "../lib/teams";

const OFFICE = [
  { to: "/season", label: "Season" },
  { to: "/predict", label: "Predictions" },
  { to: "/trades", label: "Trades" },
  { to: "/models", label: "Trust" },
  { to: "/data", label: "Data" },
];

// 1 line drawing for each page, 24 x 24.
const ICON: Record<string, string> = {
  "/": "M4 11 12 4l8 7v9h-5v-6H9v6H4z",
  "/plan": "M3 5h18v14H3zM12 5v14M12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 1 0 0-5M3 9h3v6H3M21 9h-3v6h3",
  "/sheet": "M6 3h9l4 4v14H6zM9 11h7M9 15h7",
  "/season": "M4 20V11M10 20V5M16 20v-7M21 20H3",
  "/predict": "M3 17l6-6 4 4 8-9M15 6h6v6",
  "/trades": "M4 8h15l-4-4M20 16H5l4 4",
  "/models": "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM8.5 12l2.5 2.5 4.5-5",
  "/data": "M5 6c0-4 14-4 14 0s-14 4-14 0M5 6v12c0 4 14 4 14 0V6M5 12c0 4 14 4 14 0",
};
const Icon = ({ d }: { d: string }) => (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={d} />
  </svg>
);
const PAGES = [{ to: "/", label: "Home" }, { to: "/plan", label: "Plan" }, { to: "/sheet", label: "Sheet" }, { to: "/season", label: "Season" }, { to: "/predict", label: "Predict" }, { to: "/trades", label: "Trades" }, { to: "/models", label: "Trust" }, { to: "/data", label: "Data" }];

// A team colour as light: never brighter than the text on it allows (silver and yellow are), never too dark to see.
// A navy gets some chroma, or its room would look grey.
const glow = (colour: string) => `oklch(from ${colour} clamp(0.36, l, 0.5) clamp(c, (c - 0.03) * 3, 0.1) h)`;

const HELP_KEY = "playgorithm.help"; // on: the explanations show

const TITLES: Record<string, string> = {
  "/": "Home",
  "/plan": "Game plan",
  "/sheet": "Game sheet",
  ...Object.fromEntries(OFFICE.map((o) => [o.to, o.label])),
};

// The frame of the app, with the switch of team around it.
export function Shell() {
  return (
    <EntranceProvider>
      <Frame />
    </EntranceProvider>
  );
}

function Frame() {
  const { go, covered } = useTeamSwitch();
  const { team, teams, played, games, nextGame, accounts } = useReplay();
  const past = games.slice(0, played);
  const wins = past.filter((g) => g.team_score > g.opponent_score).length;
  const losses = past.length - wins;
  const { search, pathname } = useLocation();
  const keep = search.includes("state=") ? search : ""; // keep ?state= while moving between views
  // The explanations stay hidden until the coach asks for them.
  const [quiet, setQuiet] = useState(() => window.localStorage.getItem(HELP_KEY) !== "on");
  useEffect(() => window.localStorage.setItem(HELP_KEY, quiet ? "off" : "on"), [quiet]);
  const [scores, setScores] = useState(false);
  const [more, setMore] = useState(false); // on a phone the rail holds 4 pages, and the rest opens with More
  const top = useRef<HTMLDivElement>(null);
  const rail = useRef<HTMLElement>(null);
  useEffect(() => {
    setScores(false);
    setMore(false);
  }, [pathname, team.id]);
  // A press outside, or Escape, closes what is open. Escape gives the focus back to its button.
  useEffect(() => {
    if (!scores && !more) return;
    const shut = (e: Event) => {
      if (e instanceof KeyboardEvent && e.key !== "Escape") return;
      if (e.type === "pointerdown" && (scores ? top : rail).current?.contains(e.target as Node)) return;
      if (e.type === "keydown") document.querySelector<HTMLElement>(scores ? ".top-scores" : ".rail-more")?.focus();
      setScores(false);
      setMore(false);
    };
    document.addEventListener("keydown", shut);
    document.addEventListener("pointerdown", shut);
    return () => {
      document.removeEventListener("keydown", shut);
      document.removeEventListener("pointerdown", shut);
    };
  }, [scores, more]);
  const lastId = accounts[0]?.teamId;
  const last = lastId && teams[lastId] ? { id: lastId, ...teams[lastId] } : null;
  // A page about 1 player or 1 game of the old team makes no sense for the new one.
  const navigate = useNavigate();
  const shownTeam = useRef(team.id);
  useEffect(() => {
    if (shownTeam.current === team.id) return;
    shownTeam.current = team.id;
    if (/^\/season\/./.test(pathname)) navigate("/season", { replace: true });
  }, [team.id, pathname, navigate]);
  // A title per screen, and focus on its heading after a move, so a screen reader hears the new screen.
  const first = useRef(true);
  useEffect(() => {
    // The player page sets its own title with the name once it has loaded.
    const title = TITLES[pathname] ?? (pathname.startsWith("/season/player/") ? "Player" : pathname.startsWith("/season/game/") ? "Look back" : "Not found");
    document.title = `${title} - ${team.city || "Playgorithm"}`;
  }, [pathname, team.city]);
  useEffect(() => {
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
  return (
    <div className={quiet ? "shell quiet" : "shell"} style={gameColors(team.id, nextGame?.opponent_id)}>
      <a href="#main" className="skip">
        Skip to content
      </a>
      {/* The light behind the glass: the colours of tonight's teams. */}
      <div className="aura" aria-hidden="true">
        <i style={{ background: glow("var(--us-light)") }} />
        <i style={{ background: glow("var(--them-light)") }} />
        <i />
      </div>
      <nav className={more ? "rail more" : "rail"} aria-label="Pages" ref={rail} inert={covered}>
        {PAGES.map((s, i) => (
          <NavLink key={s.to} to={`${s.to}${keep}`} end={s.to === "/"} className={i > 3 ? "extra" : undefined}>
            <Icon d={ICON[s.to] ?? ""} />
            {s.label}
          </NavLink>
        ))}
        <button className="rail-help extra" aria-pressed={!quiet} onClick={() => setQuiet(!quiet)}>
          <b aria-hidden="true">?</b>
          {quiet ? "Explain" : "Hide help"}
        </button>
        <button className="rail-more" aria-expanded={more} onClick={() => setMore(!more)}>
          <Icon d="M5 12h.1M12 12h.1M19 12h.1" />
          More
        </button>
      </nav>
      <div className="top" ref={top} inert={covered}>
        <TeamSwitcher className="top-team" label={`${team.city} ${team.name}, ${wins}-${losses}. Switch team.`}>
          <TeamLogo id={team.id} size={30} />
          <b>{team.city}</b>
          <span className="num">
            {games.length > 0 && `${wins}-${losses}`}
          </span>
          <i aria-hidden="true" />
        </TeamSwitcher>
        {last && (
          <button className="top-last" title={`Back to ${last.city} ${last.name}`} aria-label={`Back to ${last.city} ${last.name}`} onClick={(e) => go(last.id, e.currentTarget, true)}>
            <TeamLogo id={last.id} size={26} />
          </button>
        )}
        <button className="top-cal top-scores" aria-expanded={scores} onClick={() => setScores(!scores)}>
          Scores
        </button>
        <Calendar keep={keep} />
        <PlayControl />
        {scores && <Scorebar keep={keep} />}
      </div>
      <main className="main" id="main" tabIndex={-1} inert={covered}>
        <ErrorBoundary key={pathname}>
          <Outlet />
        </ErrorBoundary>
      </main>
      <PlayStage />
    </div>
  );
}

// The next game, and the calendar of the season behind it.
function Calendar({ keep }: { keep: string }) {
  const { games, played, nextGame, opponent } = useReplay();
  const calendar = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  if (!games.length)
    return (
      <span className="top-cal top-cal-wait" aria-hidden="true">
        <Icon d="M4 6h16v14H4zM4 10.5h16M8 3v4M16 3v4" />
      </span>
    );
  return (
    <>
      <button
        className="top-cal"
        aria-haspopup="dialog"
        title={nextGame ? `Game ${played + 1} of ${games.length}. Open the calendar.` : "Open the calendar"}
        onClick={() => {
          setOpen(true);
          calendar.current?.showModal();
        }}
      >
        <Icon d="M4 6h16v14H4zM4 10.5h16M8 3v4M16 3v4" />
        <span>
          {nextGame ? day(nextGame.date) : "Season over"}
          {nextGame && <span className="top-cal-opp">, {nextGame.home ? "vs" : "at"} {opponent(nextGame.opponent_id).name}</span>}
        </span>
      </button>
      <dialog ref={calendar} className="cal-dialog" aria-labelledby="cal-title" onClose={() => setOpen(false)}>
        {open && (
          <ScheduleCalendar
            onClose={() => {
              calendar.current?.close();
              setOpen(false);
            }}
            keep={keep}
          />
        )}
      </dialog>
    </>
  );
}

// The strip of scores above the header, like the scoreboard of a league site. It fills the width: the next 3 games
// when the season has them, and as many results before them as fit. Results after the replay point stay hidden.
const CARD = 132; // the smallest width of a game card, in pixels

function Scorebar({ keep }: { keep: string }) {
  const { team, games, played, opponent } = useReplay();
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
  const ahead = Math.min(3, Math.ceil(fit / 2), games.length - played);
  const from = Math.max(0, Math.min(played - (fit - ahead), games.length - fit));
  const shown = games.slice(from, from + fit);
  const close = () => {
    calendar.current?.close();
    setOpen(false);
  };
  return (
    <nav className="scorebar" aria-label={`${team.city} scores`}>
      <span className="sb-title">
        <TeamLogo id={team.id} size={20} />
        <span>
          <b>{team.name}</b>
          <small>2025-26</small>
        </span>
      </span>
      <ol className="sb-games" ref={list}>
        {shown.map((g) => {
          const index = games.indexOf(g);
          const done = index < played;
          const next = index === played;
          const won = g.team_score > g.opponent_score;
          const us = { id: team.id, abbr: team.abbr, score: g.team_score, win: won };
          const them = { id: g.opponent_id, abbr: opponent(g.opponent_id).abbr, score: g.opponent_score, win: !won };
          const rows = g.home ? [them, us] : [us, them]; // the away team on top, as on a scoreboard
          return (
            <li key={g.game_id} className={`sb-game${next ? " next" : ""}${done ? " done" : ""}`}>
              <NavLink to={next ? `/plan${keep}` : `/season${keep}`} aria-label={scoreLabel(g, done, next, opponent(g.opponent_id).name)}>
                <span className="sb-status">
                  {done ? (
                    <>
                      <WinLoss won={won} small /> Final{g.overtime ? "/OT" : ""}
                    </>
                  ) : next ? (
                    <>
                      <b className="us">Next</b> {day(g.date, false)}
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
