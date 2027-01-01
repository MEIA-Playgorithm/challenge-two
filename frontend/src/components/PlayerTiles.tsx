import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import type { GamePlayers, Lock, Locks, PlanResult } from "../api";
import { nameList, playWords, POSITION, shortNames, signed } from "../lib/format";
import { calledUp } from "../lib/squad";
import { Floor, SPOTS } from "./Court";
import { PlayerAvatar } from "./Media";

type Choice = Lock | "free";
type Props = {
  result: PlanResult;
  before: PlanResult | null;
  applied: Locks;
  dirty: boolean;
  locks: Locks;
  setLock: (id: string, l: Choice) => void;
  roster: GamePlayers;
  caps: Record<string, number>; // the most minutes of a player, from the coach
  setCap: (id: string, most: number | null) => void;
  clearCaps: () => void;
  tools: ReactNode; // what stands under the court
};

// The same choices as the minutes list: what the coach can ask for 1 player.
function choices(joined: boolean, reportOut: boolean, doubtful: boolean): { value: Choice; label: string }[] {
  if (joined)
    return [
      { value: "in", label: "App decides" },
      { value: "starter", label: "Starts" },
      { value: "free", label: "Remove" },
    ];
  if (reportOut)
    return [
      { value: "free", label: doubtful ? "Not expected" : "Out" },
      { value: "in", label: "Can play" },
      { value: "starter", label: "Starts" },
    ];
  return [
    { value: "free", label: "App decides" },
    { value: "starter", label: "Starts" },
    { value: "out", label: "Out" },
  ];
}

// The starting five on the court, and everybody else as a card. A press on a player opens the choices for him.
const LIMITS = [32, 28, 24, 20, 16, 12, 8];

export function PlayerTiles({ result, before, applied, dirty, locks, setLock, roster, caps, setCap, clearCaps, tools }: Props) {
  const [open, setOpen] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    box.current?.querySelector<HTMLElement>(".tile-menu button[aria-pressed=true]")?.focus({ preventScroll: true });
    box.current?.querySelector(".tile-menu")?.scrollIntoView({ block: "nearest" });
  }, [open]);
  // A new plan moves the cards: each one slides from its old place to its new place, so the coach can follow it.
  const places = useRef(new Map<string, { x: number; y: number }>());
  useLayoutEffect(() => {
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const next = new Map<string, { x: number; y: number }>();
    box.current?.querySelectorAll<HTMLElement>("[data-player]").forEach((el) => {
      const card = el.parentElement!;
      const place = { x: card.offsetLeft, y: card.offsetTop };
      const old = places.current.get(el.dataset.player!);
      next.set(el.dataset.player!, place);
      if (!calm && old && (old.x !== place.x || old.y !== place.y))
        card.animate([{ transform: `translate(${old.x - place.x}px, ${old.y - place.y}px)` }, { transform: "translate(0px, 0px)" }], { duration: 280, easing: "cubic-bezier(0.22, 1, 0.36, 1)", composite: "add" });
    });
    places.current = next;
  }, [result]);
  // A limit for the whole team is 1 line, and not a label on every player. A player with another limit keeps his label.
  const limits = Object.values(caps);
  const shared = [...new Set(limits)].find((n) => limits.filter((x) => x === n).length >= 5);
  const names = shortNames(result.players);
  const unknown = roster.players.filter((p) => !p.prediction && !result.players.some((x) => x.player_id === p.player_id));
  const minutes = new Map(result.plan?.minutes.map((m) => [m.player_id, m.minutes]) ?? []);
  const earlier = before?.plan ? new Map(before.plan.minutes.map((m) => [m.player_id, m.minutes])) : null;
  const starters = new Set(result.plan?.starters.map((s) => s.player_id) ?? []);
  const max = result.limits.max_player;
  const sorted = [...result.players].sort((a, b) => (minutes.get(b.player_id) ?? 0) - (minutes.get(a.player_id) ?? 0) || b.value_per_minute - a.value_per_minute);
  // Each starter stands on the place of his slot.
  const spots = new Map<string, { slot: string; at: [number, number] }>();
  const used: Record<string, number> = {};
  for (const s of result.plan?.starters ?? []) {
    const n = used[s.slot] ?? 0;
    used[s.slot] = n + 1;
    spots.set(s.player_id, { slot: s.slot, at: SPOTS[s.slot]?.[n] ?? [200, 200] });
  }
  // A whole team that played yesterday is 1 line, and not the same words on every card.
  const tired = sorted.filter((p) => p.tired && minutes.get(p.player_id));
  const teamTired = tired.length >= 5;
  const rested = sorted.filter((p) => !p.tired && minutes.get(p.player_id));
  const called = roster.players.filter((p) => calledUp(p) && !locks[p.player_id]);
  const groups = [
    { title: "Bench", players: sorted.filter((p) => !starters.has(p.player_id) && minutes.get(p.player_id)) },
    { title: "Not playing", players: sorted.filter((p) => !minutes.get(p.player_id)) },
  ];
  const close = (id: string) => {
    setOpen(null);
    window.setTimeout(() => box.current?.querySelector<HTMLElement>(`[data-player="${id}"]`)?.focus(), 0);
  };
  const card = (p: (typeof sorted)[number]) => {
    const spot = spots.get(p.player_id);
    const m = minutes.get(p.player_id) ?? 0;
    const lock: Choice = locks[p.player_id] ?? "free";
    const waiting = lock !== (applied[p.player_id] ?? "free");
    const known = roster.players.find((x) => x.player_id === p.player_id);
    const options = choices(known?.joined ?? false, p.availability === 0, known?.play_chance != null && known.status !== "Out");
    const change = earlier ? m - (earlier.get(p.player_id) ?? 0) : 0;
    const chosen = options.find((o) => o.value === lock)?.label ?? "App decides";
    return (
      <li
        key={p.player_id}
        style={spot && { left: `${spot.at[0] / 4}%`, top: `${spot.at[1] / 3.76}%` }}
        className={`tile${spot ? " spot-tile" : ""}${waiting ? " changed" : ""}${m ? "" : " off"}`}
      >
        <button
          className="tile-face"
          data-player={p.player_id}
          aria-expanded={open === p.player_id}
          aria-label={`${p.name}, ${spot ? `starts as ${POSITION[spot.slot] ?? spot.slot}, ` : ""}${m} minutes, your choice: ${chosen}${waiting ? ", plan not updated" : ""}`}
          onClick={() => setOpen(p.player_id)}
        >
          <PlayerAvatar id={p.player_id} size={74} />
          <b className="tile-min num">{m}</b>
          {change !== 0 && <small className={`tile-change num ${change > 0 ? "" : "ball"}`}>{signed(change, 0)}</small>}
          <span className="tile-name">{names.get(p.player_id)}</span>
          <span className="tile-bar" aria-hidden="true">
            <i style={{ width: `${(m / max) * 100}%` }} />
            <u style={{ left: `${Math.min(1, p.predicted_minutes / max) * 100}%` }} />
          </span>
          {!m && lock === "free" && (p.availability > 0 || !playWords(known)) && <small className="tile-chance">{p.availability === 0 ? (known?.missed_games && known.status !== "Out" ? `Away ${known.missed_games} ${known.missed_games === 1 ? "game" : "games"}` : (known?.status ?? "Out")) : "Not chosen"}</small>}
          {p.tired && !teamTired && <small className="tile-tired">played yesterday</small>}
          {lock === "free" && (m > 0 || p.availability === 0) && playWords(known) && <small className="tile-chance">{playWords(known)}</small>}
          {waiting || lock !== "free" ? <em>{chosen}</em> : m > 0 && caps[p.player_id] !== undefined && caps[p.player_id] !== shared && <em>{`max ${caps[p.player_id]}`}</em>}
        </button>
        {open === p.player_id && (
          <div
            className="tile-menu"
            role="group"
            aria-label={`Your choice for ${p.name}`}
            onKeyDown={(e) => e.key === "Escape" && close(p.player_id)}
            onBlur={(e) => !e.currentTarget.contains(e.relatedTarget) && setOpen(null)}
          >
            <b>{names.get(p.player_id)}</b>
            {options.map((o) => (
              <button
                key={o.value}
                aria-pressed={o.value === lock}
                onClick={() => {
                  setLock(p.player_id, o.value);
                  close(p.player_id);
                }}
              >
                {o.label}
              </button>
            ))}
            {lock !== "out" && p.availability > 0 && (
              <label className="tile-limit">
                At most
                <select value={caps[p.player_id] ?? ""} onChange={(e) => { setCap(p.player_id, e.target.value ? Number(e.target.value) : null); close(p.player_id); }}>
                  <option value="">no limit</option>
                  {LIMITS.map((n) => (
                    <option key={n} value={n}>
                      {n} min
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
        )}
      </li>
    );
  };
  return (
    <div className={dirty ? "tiles on-court waiting" : "tiles on-court"} ref={box}>
      <div className="five-side">
        <ul className="five" aria-label="Starting five">
          <svg viewBox="0 0 400 376" aria-hidden="true">
            <Floor />
          </svg>
          {sorted.filter((p) => starters.has(p.player_id)).map(card)}
        </ul>
        {tools}
      </div>
      <div className="scroll">
      {limits.length > 0 && (
        <p className="tired-line">
          {shared === undefined ? `${nameList(Object.keys(caps).map((id) => names.get(id) ?? id))}: a limit of minutes.` : `A limit of ${shared} minutes for ${limits.filter((n) => n === shared).length >= result.players.length ? "every player" : "most players"}.`}{" "}
          <button className="linklike" onClick={clearCaps}>
            Remove {limits.length === 1 ? "the limit" : "the limits"}
          </button>
        </p>
      )}
      {called.length > 0 && <p className="tired-line">Few players are left, so the plan also counts on {nameList(called.map((p) => names.get(p.player_id) ?? p.name))}.</p>}
      {teamTired && (
        <p className="tired-line">
          The team played yesterday{rested.length > 0 ? `, but not ${nameList(rested.map((p) => names.get(p.player_id) ?? p.name))}` : ""}.
        </p>
      )}
      {groups
        .filter((g) => g.players.length > 0)
        .map((g) => (
          <section key={g.title}>
            <h3>{g.title}</h3>
            <ul>
              {g.players.map(card)}
            </ul>
          </section>
        ))}
      {unknown.length > 0 && <p className="faint caveat">No earlier game, so the app cannot plan: {unknown.map((p) => p.name).join(", ")}</p>}
      </div>
    </div>
  );
}
