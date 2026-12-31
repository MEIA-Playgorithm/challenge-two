import { useEffect, useRef, useState } from "react";
import type { GamePlayers, GameRead } from "../api";
import { TeamLogo } from "../components/Media";
import { Src } from "../components/ui";
import { pct, signed } from "../lib/format";
import { shortOfPlayers } from "../lib/plans";
import { useReplay, type TriedPlan } from "../state/replay";
import { minuteChanges, planName, playerName, pointsBetween, type MinuteChange } from "./planText";

type Props = {
  tab: string;
  moves: number; // goes up when the coach presses a tab
  tried: TriedPlan[];
  current: number;
  fresh: boolean; // the coach has just made the shown plan
  base: number; // the plan that the shown plan is compared with
  pending: string[]; // what the coach changed since the shown plan
  busy: boolean;
  error: string | null;
  refresh: () => void;
  undo: () => void;
  load: (i: number) => void;
  read: GameRead;
  roster: GamePlayers;
  oppId: string;
  oppCity: string;
};

const SAME = 0.5; // plans closer than this in win chance, in points, count as about the same

// The strip next to the title of the game plan, the same on every tab: the win chance and the name of the plan. The
// name opens every plan. What to press after a change, and what a change did, floats at the bottom of the page.
export function PlanSide({ tab, moves, tried, current, fresh, base, pending, busy, error, refresh, undo, load, read, roster, oppId, oppCity }: Props) {
  const { team } = useReplay();
  const [seen, setSeen] = useState<number | null>(null); // the plan whose result the coach has closed
  // The result floats over the page. On another tab it would hide what the coach wants to see, so it closes.
  // A plan chosen in Strategy opens Rotation by itself: then the result stays.
  const moved = useRef(moves);
  useEffect(() => {
    if (moved.current !== moves) setSeen(current);
    moved.current = moves;
  }, [moves, current]);
  // The button that the coach pressed is gone after an update, so the focus goes to the name of the new plan.
  const head = useRef<HTMLButtonElement>(null);
  const count = useRef(tried.length);
  useEffect(() => {
    if (fresh && tried.length > count.current) head.current?.focus({ preventScroll: true });
    count.current = tried.length;
  }, [tried.length, fresh]);
  const shown = tried[current] ?? tried[0]!;
  const best = tried[0]!;
  const win = shown.score.win_probability;
  const name = playerName(roster);
  const own = [...tried.keys()].filter((i) => tried[i]!.own).reverse();
  const styles = [...tried.keys()].filter((i) => i > 0 && !tried[i]!.own);
  const gap = (i: number) => {
    const p = tried[i]!.score.win_probability;
    return p === null || best.score.win_probability === null ? null : pointsBetween(p, best.score.win_probability);
  };
  const widest = Math.max(0, ...styles.map((i) => Math.abs(gap(i) ?? 0)));
  const about = (i: number) => {
    const t = tried[i]!;
    if (!t.score.result.plan) return t.score.result.lock_error ?? "No plan is possible";
    if (i === 0) return "What the app suggests for this game";
    if (t.own) return t.summary;
    const moved = minuteChanges(t.score, best.score);
    return moved.length ? short(moved, name, 3) : "Same minutes as the recommended plan";
  };
  const item = (i: number) => {
    const p = tried[i]!.score.win_probability;
    return (
      <li key={i}>
        <button aria-pressed={i === current} onClick={() => {
            load(i);
            setMenu(false);
          }}>
          <span>{planName(tried, i)}</span>
          <b className="num">{p === null ? "No plan" : pct(p, 1)}</b>
          <span className="sub">{about(i)}</span>
        </button>
      </li>
    );
  };
  const [menu, setMenu] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!menu) return;
    const shut = (e: Event) => {
      if (e instanceof KeyboardEvent && e.key !== "Escape") return;
      if (e.type === "pointerdown" && box.current?.contains(e.target as Node)) return;
      setMenu(false);
      if (e.type === "keydown") head.current?.focus();
    };
    document.addEventListener("keydown", shut);
    document.addEventListener("pointerdown", shut);
    return () => {
      document.removeEventListener("keydown", shut);
      document.removeEventListener("pointerdown", shut);
    };
  }, [menu]);
  const usual = read.win.win_probability;
  return (
    <aside className={pending.length > 0 ? "hub-side plan-strip old" : "hub-side plan-strip"} aria-label="Your plan" ref={box}>
      {win !== null && (
        <div className="strip-win">
          <TeamLogo id={team.id} size={30} />
          <Src k="winPlan">
            <b className="num" aria-label={`${team.city} ${pct(win)} to win`}>{pct(win)}</b>
          </Src>
          <span className="win-bar" aria-hidden="true">
            <i style={{ width: `${win * 100}%` }} />
            <i />
          </span>
          <span className="num strip-them" aria-label={`${oppCity} ${100 - parseInt(pct(win))}%`}>{100 - parseInt(pct(win))}%</span>
          <TeamLogo id={oppId} size={30} />
        </div>
      )}
      <button className="strip-plan" ref={head} disabled={tried.every((t) => t.score.win_probability === null)} aria-expanded={menu} onClick={() => setMenu(!menu)}>
        {planName(tried, current)}
        {pending.length > 0 && <span className="sr-only">, before your changes</span>}
        <i aria-hidden="true" />
      </button>
      {menu && (
        <div className="strip-menu">
          <h2>Your plans</h2>
          <ul className="tried">
            {own.map(item)}
            {item(0)}
          </ul>
          {styles.length > 0 && (
            <>
              <h2>
                Other styles{best.score.win_probability !== null && widest < SAME ? ": about the same win chance" : ""}
              </h2>
              <ul className="tried">{styles.map(item)}</ul>
            </>
          )}
          {win !== null && pct(win) !== pct(usual) && (
            <p className="dim">
              <Src k="win">{pct(usual, 1)}</Src> with the usual minutes, {pct(win, 1)} with this plan.{shortOfPlayers(shown.score, usual) && " Short of players: nobody may play more than 36 minutes."}
            </p>
          )}
        </div>
      )}
      <div role="status" className="plan-status">
        {error && (
          <div className="plan-card pending float">
            <h3>The plan was not updated</h3>
            <p>{error}</p>
          </div>
        )}
        {pending.length > 0 ? (
          <div className="plan-card pending float">
            <h3>Plan not updated</h3>
            <p className="plan-pending">{pending.join(", ")}</p>
            <div className="plan-actions">
              <button className="btn primary" onClick={() => !busy && refresh()} aria-disabled={busy}>
                {busy ? "Updating the plan" : "Update the plan"}
              </button>
              <button className="btn" onClick={() => !busy && undo()} aria-disabled={busy}>
                Undo
              </button>
            </div>
          </div>
        ) : win === null ? null : (
          current !== base && fresh && seen !== current && !menu && <Changed minutes={tab !== "rotation"} tried={tried} current={current} base={base} name={name} load={load} close={() => setSeen(current)} />
        )}
      </div>
    </aside>
  );
}

const short = (moved: MinuteChange[], name: (id: string) => string, most: number) =>
  `${moved
    .slice(0, most)
    .map((m) => `${name(m.id)} ${signed(m.change, 0)}`)
    .join(", ")}${moved.length > most ? ` and ${moved.length - most} more` : ""} (minutes)`;

// What the shown plan changed against the plan before it: the win chance and the minutes. It
// floats over the page until the coach closes it or opens another tab. Rotation shows the minutes on each player, so
// there the note keeps only the win chance.
type ChangedProps = { minutes: boolean; tried: TriedPlan[]; current: number; base: number; name: (id: string) => string; load: (i: number) => void; close: () => void };

function Changed({ minutes, tried, current, base, name, load, close }: ChangedProps) {
  const now = tried[current]!;
  const before = tried[base]!;
  const a = before.score.win_probability;
  const b = now.score.win_probability;
  const moved = minuteChanges(now.score, before.score);
  const up = moved.filter((m) => m.change > 0);
  const down = moved.filter((m) => m.change < 0);
  const back = (
    <div className="plan-back">
      {(a !== null || b === null) && (
        <button className="linklike" onClick={() => load(base)}>
          Go back to {base === 0 ? "the recommended plan" : planName(tried, base)}
        </button>
      )}
      <button className="btn small plan-close" onClick={close}>
        Close
      </button>
    </div>
  );
  if (b === null)
    return (
      <div className="plan-card pending float">
        <h3>No plan is possible</h3>
        <p>{now.score.result.lock_error ?? "These choices leave no valid lineup."}</p>
        {back}
      </div>
    );
  const points = a === null ? null : pointsBetween(b, a);
  const list = (items: MinuteChange[]) => items.map((m) => `${name(m.id)} ${signed(m.change, 0)}`).join(", ");
  return (
    <div className="plan-card float">
      {a !== null && points !== null && (
        <>
          <p className="plan-delta num">
            {pct(a, 1)} <span aria-hidden="true">→</span>
            <span className="sr-only">to</span> <b>{pct(b, 1)}</b>
          </p>
          <h3 className={points > 0 ? "mint" : points < 0 ? "ball" : undefined}>
            {points === 0 ? "The win chance is the same" : `${Math.abs(points) < SAME ? "About the same win chance" : points > 0 ? "A better win chance" : "A lower win chance"}`}
          </h3>
        </>
      )}
      {moved.length === 0 && <p>Nobody's minutes changed.</p>}
      {minutes && up.length > 0 && (
        <p>
          <b>More minutes:</b> {list(up)}
        </p>
      )}
      {minutes && down.length > 0 && (
        <p>
          <b>Fewer minutes:</b> {list(down)}
        </p>
      )}
      {back}
    </div>
  );
}
