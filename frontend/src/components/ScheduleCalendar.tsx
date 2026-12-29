import { useState } from "react";
import { Link } from "react-router-dom";
import type { SeasonGame } from "../api";
import { day, gameCount } from "../lib/format";
import { useReplay } from "../state/replay";
import { TeamLogo } from "./Media";

const WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

const monthKey = (date: string) => date.slice(0, 7);

// A month grid of the season of the team. Results show up to the replay point; later games show the date and time only.
export function ScheduleCalendar({ onClose, keep }: { onClose: () => void; keep: string }) {
  const { games, played, opponent, setPlayed } = useReplay();
  const months = Array.from(new Set(games.map((g) => monthKey(g.date))));
  const start = monthKey((games[played] ?? games[games.length - 1])?.date ?? "2025-10-01");
  const [month, setMonth] = useState(Math.max(0, months.indexOf(start)));
  const key = months[month] ?? start;
  const [year, mon] = key.split("-").map(Number) as [number, number];
  const first = new Date(Date.UTC(year, mon - 1, 1));
  const days = new Date(Date.UTC(year, mon, 0)).getUTCDate();
  const offset = (first.getUTCDay() + 6) % 7; // Monday first
  const byDate = new Map(games.map((g, i) => [g.date, { g, i }]));
  const inMonth = games.map((g, i) => ({ g, i })).filter(({ g }) => monthKey(g.date) === key);
  const playedInMonth = inMonth.filter(({ i }) => i < played);
  const wins = playedInMonth.filter(({ g }) => g.team_score > g.opponent_score).length;
  const cells = Array.from({ length: Math.ceil((offset + days) / 7) * 7 }, (_, k) => k - offset + 1);

  return (
    <div className="cal">
      <header className="cal-head">
        <button className="cal-nav" onClick={() => setMonth((m) => Math.max(0, m - 1))} disabled={month === 0} aria-label="Previous month">
          <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
            <path d="M9 2 4 7l5 5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
        <h2 id="cal-title">
          {MONTHS[mon - 1]} {year}
        </h2>
        <button
          className="cal-nav"
          onClick={() => setMonth((m) => Math.min(months.length - 1, m + 1))}
          disabled={month >= months.length - 1}
          aria-label="Next month"
        >
          <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
            <path d="m5 2 5 5-5 5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
        <span className="cal-summary">
          {gameCount(inMonth.length)}
          {playedInMonth.length > 0 && (
            <>
              {" "}· <b className="mint">{wins}</b> W <b className="red">{playedInMonth.length - wins}</b> L
            </>
          )}
        </span>
        <button className="cal-close" onClick={onClose} aria-label="Close the calendar">
          <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
            <path d="M3 3l8 8M11 3l-8 8" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </button>
      </header>
      <div className="cal-months" role="tablist" aria-label="Months">
        {months.map((m, i) => (
          <button key={m} role="tab" aria-selected={i === month} className={i === month ? "on" : undefined} onClick={() => setMonth(i)}>
            {MONTHS[Number(m.slice(5)) - 1]!.slice(0, 3)}
          </button>
        ))}
      </div>
      <div className="cal-grid" role="grid" aria-labelledby="cal-title">
        {WEEK.map((w) => (
          <div key={w} className="cal-week" role="columnheader">
            {w}
          </div>
        ))}
        {cells.map((d, k) => {
          if (d < 1 || d > days) return <div key={k} className="cal-day empty" role="gridcell" />;
          const date = `${key}-${String(d).padStart(2, "0")}`;
          const hit = byDate.get(date);
          if (!hit) {
            return (
              <div key={k} className="cal-day" role="gridcell">
                <span className="cal-num">{d}</span>
              </div>
            );
          }
          return (
            <GameCell
              key={k}
              d={d}
              g={hit.g}
              state={hit.i < played ? "done" : hit.i === played ? "next" : "later"}
              name={opponent(hit.g.opponent_id)}
              keep={keep}
              onPick={() => {
                // A played game: the replay point moves after it. A later game: it becomes the next game.
                setPlayed(hit.i < played ? hit.i + 1 : hit.i);
                onClose();
              }}
              onPlan={onClose}
            />
          );
        })}
      </div>
      <p className="cal-note">
        Results show up to the replay point. Click a played game to go back to just after it, or a later game to jump
        forward to it (it becomes the next game). The next game opens its plan.
      </p>
    </div>
  );
}

function GameCell({
  d,
  g,
  state,
  name,
  keep,
  onPick,
  onPlan,
}: {
  d: number;
  g: SeasonGame;
  state: "done" | "next" | "later";
  name: { city: string; name: string; abbr: string };
  keep: string;
  onPick: () => void;
  onPlan: () => void;
}) {
  const won = g.team_score > g.opponent_score;
  const where = g.home ? "vs" : "at";
  const body = (
    <>
      <span className="cal-num">{d}</span>
      <span className="cal-opp">
        <span className="cal-where">{where}</span>
        <TeamLogo id={g.opponent_id} size={26} />
        <b>{name.abbr}</b>
      </span>
      {state === "done" ? (
        <span className={`cal-result ${won ? "win" : "loss"}`}>
          {won ? "W" : "L"} {g.team_score}-{g.opponent_score}
          {g.overtime ? " OT" : ""}
        </span>
      ) : (
        <span className="cal-result">{state === "next" ? "Next" : g.tip ? `${g.tip} ET` : g.home ? "Home" : "Away"}</span>
      )}
    </>
  );
  const label = `${day(g.date)}, ${where} ${name.city} ${name.name}`;
  if (state === "next") {
    return (
      <Link role="gridcell" to={`/plan${keep}`} className={`cal-day game next ${g.home ? "home" : "away"}`} onClick={onPlan} aria-label={`${label}, next game: open the plan`}>
        {body}
      </Link>
    );
  }
  if (state === "done") {
    return (
      <button
        role="gridcell"
        className={`cal-day game done ${g.home ? "home" : "away"}`}
        onClick={onPick}
        aria-label={`${label}, ${won ? "won" : "lost"} ${g.team_score} to ${g.opponent_score}: move the replay point after this game`}
      >
        {body}
      </button>
    );
  }
  return (
    <button role="gridcell" className={`cal-day game later ${g.home ? "home" : "away"}`} onClick={onPick} aria-label={`${label}: move the replay point forward to this game`}>
      {body}
    </button>
  );
}
