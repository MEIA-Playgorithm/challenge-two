import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { SEASON, type PlayerHistory } from "../api";
import { f1, season } from "../lib/format";
import { TeamLogo } from "./Media";

// A listbox for the season: each option shows the team logos and the games and points of that season.
export function SeasonPicker({
  value,
  choices,
  seasons,
  onChange,
}: {
  value: number;
  choices: number[];
  seasons: PlayerHistory["seasons"];
  onChange: (s: number) => void;
}) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(Math.max(0, choices.indexOf(value)));
  const box = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const id = "season-picker";

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (!box.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    list.current?.focus();
    return () => document.removeEventListener("mousedown", close);
  }, [open]);
  useEffect(() => {
    list.current?.querySelector(`[data-i="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active, open]);

  const pick = (i: number) => {
    setOpen(false);
    const s = choices[i];
    if (s !== undefined && s !== value) onChange(s);
  };
  const onKey = (e: KeyboardEvent) => {
    const keys: Record<string, () => void> = {
      ArrowDown: () => setActive((i) => Math.min(choices.length - 1, i + 1)),
      ArrowUp: () => setActive((i) => Math.max(0, i - 1)),
      Home: () => setActive(0),
      End: () => setActive(choices.length - 1),
      Enter: () => pick(active),
      " ": () => pick(active),
      Escape: () => setOpen(false),
      Tab: () => setOpen(false),
    };
    const run = keys[e.key];
    if (!run) return;
    if (e.key !== "Tab") e.preventDefault();
    run();
  };

  return (
    <div className="season-pick" ref={box}>
      <span className="season-pick-label" id={`${id}-label`}>
        Season
      </span>
      <button
        type="button"
        className="season-pick-button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-labelledby={`${id}-label ${id}-value`}
        onClick={() => {
          setActive(Math.max(0, choices.indexOf(value)));
          setOpen((o) => !o);
        }}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            setActive(Math.max(0, choices.indexOf(value)));
            setOpen(true);
          }
        }}
      >
        <span id={`${id}-value`}>{season(value)}</span>
        {value === SEASON && <span className="season-tag">Replay</span>}
        <svg className="season-chevron" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
          <path d="M3 5l4 4 4-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      {open && (
        <ul
          ref={list}
          className="season-menu"
          role="listbox"
          tabIndex={-1}
          aria-labelledby={`${id}-label`}
          aria-activedescendant={`${id}-opt-${active}`}
          onKeyDown={onKey}
        >
          {choices.map((s, i) => {
            const rows = seasons.filter((x) => x.season_start === s);
            const games = rows.reduce((a, x) => a + x.games, 0);
            const points = games ? rows.reduce((a, x) => a + x.points * x.games, 0) / games : null;
            return (
              <li
                key={s}
                id={`${id}-opt-${i}`}
                data-i={i}
                role="option"
                aria-selected={s === value}
                className={`season-option${i === active ? " active" : ""}`}
                onMouseEnter={() => setActive(i)}
                onClick={() => pick(i)}
              >
                <span className="season-option-year num">{season(s)}</span>
                <span className="season-option-teams">
                  {rows.map((x) => (x.team_id ? <TeamLogo key={x.team_id} id={x.team_id} size={18} /> : null))}
                </span>
                <span className="season-option-meta">
                  {s === SEASON ? (
                    <span className="season-tag">Replay</span>
                  ) : (
                    <>
                      <b className="num">{games}</b> GP · <b className="num">{f1(points)}</b> PTS
                    </>
                  )}
                </span>
                {s === value && (
                  <svg className="season-check" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
                    <path d="M2.5 7.5l3 3 6-7" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
