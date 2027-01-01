import { useEffect, useRef, useState } from "react";
import { DEMO_PLAYED, useReplay } from "../state/replay";
import { usePlay, type Goal } from "../state/play";
import { day, gameCount } from "../lib/format";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

// The places to go from today: a few games, the end of the month, the end of the season, or the next news.
export function useGoals(): Goal[] {
  const { games, played } = useReplay();
  const next = games[played];
  if (!next) return [];
  const left = games.length - played;
  const month = next.date.slice(0, 7);
  const monthEnd = games.findIndex((g, i) => i >= played && g.date.slice(0, 7) !== month);
  const goals: Goal[] = [];
  if (left > 1) goals.push({ label: "Until something changes", until: games.length, careful: true });
  if (left > 5) goals.push({ label: "The next 5 games", until: played + 5 });
  if (monthEnd > 0 && monthEnd - played > 1) goals.push({ label: `To the end of ${MONTHS[Number(month.slice(5)) - 1]}`, until: monthEnd });
  goals.push({ label: "To the end of the season", until: games.length });
  return goals;
}

const Triangle = () => (
  <svg width="13" height="14" viewBox="0 0 13 14" aria-hidden="true">
    <path d="M1.5 1.6v10.8a.9.9 0 0 0 1.4.8l8.7-5.4a.9.9 0 0 0 0-1.6L2.9.8a.9.9 0 0 0-1.4.8z" fill="currentColor" />
  </svg>
);

const Again = () => (
  <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true">
    <path d="M3 3v3.6h3.6M3.4 6.4A5.4 5.4 0 1 1 2.7 9.6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

// The way forward, the same on every page: play the next game, or skip ahead.
export function PlayControl({ large = false, main = true }: { large?: boolean; main?: boolean }) {
  const { games, played, nextGame, opponent, setPlayed } = useReplay();
  const { playNext, run } = usePlay();
  const goals = useGoals();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const shut = (e: Event) => {
      if (e instanceof KeyboardEvent && e.key !== "Escape") return;
      if (e.type === "pointerdown" && box.current?.contains(e.target as Node)) return;
      setOpen(false);
      if (e.type === "keydown") box.current?.querySelector<HTMLElement>(".play-more")?.focus();
    };
    document.addEventListener("keydown", shut);
    document.addEventListener("pointerdown", shut);
    return () => {
      document.removeEventListener("keydown", shut);
      document.removeEventListener("pointerdown", shut);
    };
  }, [open]);
  if (!games.length) return null;
  const pick = (act: () => void) => () => {
    setOpen(false);
    act();
  };
  const demo = games[DEMO_PLAYED];
  return (
    <div className={`play${large ? " large" : ""}${main ? "" : " second"}`} ref={box}>
      {nextGame ? (
        <button className="play-next" onClick={playNext} aria-label={`${large ? "Play this game" : "Play the game"} ${nextGame.home ? "against" : "at"} ${opponent(nextGame.opponent_id).name}`}>
          <Triangle />
          <span>{large ? "Play this game" : "Play"}</span>
        </button>
      ) : (
        <button className="play-next" onClick={() => setPlayed(0)} aria-label="Start again">
          <Again />
          <span>Start again</span>
        </button>
      )}
      <button className="play-more" aria-expanded={open} aria-label="Move in the season" title="Move in the season" onClick={() => setOpen(!open)}>
        <i aria-hidden="true" />
      </button>
      {open && (
        <div className="play-menu">
          {goals.length > 0 && <h2>Skip ahead</h2>}
          {goals.map((g) => (
            <button key={g.label} onClick={pick(() => run(g))}>
              <b>{g.label}</b>
              {g.careful ? <small className="wide">Stops when a key player is out or back, or after 3 or 5 losses in a row</small> : !/\d/.test(g.label) && <small>{gameCount(g.until - played)}</small>}
            </button>
          ))}
          {demo && played < DEMO_PLAYED && (
            <button onClick={pick(() => setPlayed(DEMO_PLAYED))}>
              <b>Middle of the season</b>
              <small>{day(demo.date)}</small>
            </button>
          )}
          {played > 0 && <h2>Go back</h2>}
          {played > 0 && (
            <button onClick={pick(() => setPlayed(played - 1))}>
              <b>1 game</b>
              <small>{day(games[played - 1]!.date)}</small>
            </button>
          )}
          {played > 0 && nextGame && (
            <button onClick={pick(() => setPlayed(0))}>
              <b>Start of the season</b>
              <small>{day(games[0]!.date)}</small>
            </button>
          )}
          {demo && played > DEMO_PLAYED && (
            <button onClick={pick(() => setPlayed(DEMO_PLAYED))}>
              <b>Middle of the season</b>
              <small>{day(demo.date)}</small>
            </button>
          )}
        </div>
      )}
    </div>
  );
}
