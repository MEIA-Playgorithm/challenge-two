import { useState } from "react";
import { Link } from "react-router-dom";
import type { GamePlayers, GameRead } from "../api";
import { WinBar } from "../components/charts";
import { Src } from "../components/ui";
import { nameList, pct, signed } from "../lib/format";
import { useReplay, type TriedPlan } from "../state/replay";
import { minuteChanges, missingPush, planName, playerName, pointsBetween, unreportedOut, type MinuteChange } from "./planText";

type Props = {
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

// The game plan card of the hub: the win chance of the plan, what to press after a change, what the change did,
// and the way back to every plan.
export function PlanSide({ tried, current, fresh, base, pending, busy, error, refresh, undo, load, read, roster, oppId, oppCity }: Props) {
  const { team } = useReplay();
  const [open, setOpen] = useState(false);
  const [seen, setSeen] = useState<number | null>(null); // the plan whose result the coach has closed on a small screen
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
        <button aria-pressed={i === current} onClick={() => load(i)}>
          <span>{planName(tried, i)}</span>
          <b className="num">{p === null ? "No plan" : pct(p, 1)}</b>
          <span className="sub">{about(i)}</span>
        </button>
      </li>
    );
  };
  return (
    <aside className="board hub-side" aria-labelledby="gp-h">
      <header>
        <h2 id="gp-h">{planName(tried, current)}</h2>
      </header>
      {win === null ? <p className="dim">No win chance yet.</p> : <WinBar p={win} us={team.city} them={oppCity} src="winPlan" usId={team.id} themId={oppId} />}

      {error && (
        <div className="notice" role="alert" style={{ marginTop: 10 }}>
          <span>The plan was not updated. {error}</span>
        </div>
      )}
      <div role="status" className="plan-status">
        {pending.length > 0 ? (
          <div className="plan-card pending float">
            <h3>Not counted yet</h3>
            <p>{pending.join(", ")}</p>
            <div className="plan-actions">
              <button className="btn primary" onClick={refresh} disabled={busy}>
                {busy ? "Updating the plan" : "Update the plan"}
              </button>
              <button className="btn" onClick={undo} disabled={busy}>
                Undo
              </button>
            </div>
          </div>
        ) : current !== base ? (
          <Changed tried={tried} current={current} base={base} name={name} load={load} float={fresh && seen !== current} close={() => setSeen(current)} />
        ) : (
          <Start read={read} plan={shown} roster={roster} />
        )}
      </div>

      <h3 className="plan-h3">Your plans</h3>
      <ul className="tried">
        {own.map(item)}
        {item(0)}
        {styles.length > 0 && (
          <li>
            <details className="plan-styles" open={open || styles.includes(current)} onToggle={(e) => setOpen(e.currentTarget.open)}>
              <summary>
                {styles.length} other styles of play{best.score.win_probability !== null && widest < SAME ? ": about the same win chance" : ""}
              </summary>
              <ul className="tried">{styles.map(item)}</ul>
            </details>
          </li>
        )}
      </ul>
    </aside>
  );
}

const short = (moved: MinuteChange[], name: (id: string) => string, most: number) =>
  `${moved
    .slice(0, most)
    .map((m) => `${name(m.id)} ${signed(m.change, 0)}`)
    .join(", ")}${moved.length > most ? ` and ${moved.length - most} more` : ""} (minutes)`;

// What the shown plan changed against the plan before it: the win chance and the minutes. On a small screen a new
// result floats over the page until the coach closes it.
type ChangedProps = { tried: TriedPlan[]; current: number; base: number; name: (id: string) => string; load: (i: number) => void; float: boolean; close: () => void };

function Changed({ tried, current, base, name, load, float, close }: ChangedProps) {
  const now = tried[current]!;
  const before = tried[base]!;
  const a = before.score.win_probability;
  const b = now.score.win_probability;
  const moved = minuteChanges(now.score, before.score);
  const up = moved.filter((m) => m.change > 0);
  const down = moved.filter((m) => m.change < 0);
  const back = (
    <div className="plan-back">
      <button className="linklike" onClick={() => load(base)}>
        Go back to {base === 0 ? "the recommended plan" : planName(tried, base)}
      </button>
      {float && (
        <button className="btn small plan-close" onClick={close}>
          Close
        </button>
      )}
    </div>
  );
  if (b === null)
    return (
      <div className={`plan-card pending${float ? " float" : ""}`}>
        <h3>No plan is possible</h3>
        <p>{now.score.result.lock_error ?? "These choices leave no valid lineup."}</p>
        {back}
      </div>
    );
  const points = a === null ? null : pointsBetween(b, a);
  const list = (items: MinuteChange[]) => items.map((m) => `${name(m.id)} ${signed(m.change, 0)}`).join(", ");
  return (
    <div className={`plan-card${float ? " float" : ""}`}>
      {a !== null && points !== null && (
        <>
          <p className="plan-delta num">
            {pct(a, 1)} <span aria-hidden="true">→</span>
            <span className="sr-only">to</span> <b>{pct(b, 1)}</b>
          </p>
          <h3 className={points > 0 ? "mint" : points < 0 ? "ball" : undefined}>
            {points === 0 ? "The win chance is the same" : `${Math.abs(points) < SAME ? "About the same: " : ""}${Math.abs(points).toFixed(1)} points ${points > 0 ? "higher" : "lower"}`}
          </h3>
        </>
      )}
      {moved.length === 0 && <p>Nobody's minutes changed.</p>}
      {up.length > 0 && (
        <p>
          <b>More minutes:</b> {list(up)}
        </p>
      )}
      {down.length > 0 && (
        <p>
          <b>Fewer minutes:</b> {list(down)}
        </p>
      )}
      {back}
    </div>
  );
}

// Before any change: what the coach can do, and why this number is not the one of the Predictions page.
function Start({ read, plan, roster }: { read: GameRead; plan: TriedPlan; roster: GamePlayers }) {
  const win = plan.score.win_probability;
  const before = read.win.win_probability;
  const differs = win !== null && Math.abs(win - before) >= 0.005;
  const absent = unreportedOut(plan.score, roster);
  const because = missingPush(plan.score, read) <= -0.05 && absent.length > 0;
  const one = absent.length === 1;
  if (win === null)
    return (
      <div className="plan-card pending">
        <h3>The app cannot make a plan yet</h3>
        <p>{plan.score.result.lock_error ?? "There is no valid lineup."}</p>
        <Link className="btn small primary" to="/plan?tab=rotation">
          Choose who plays
        </Link>
      </div>
    );
  return (
    <p className="faint plan-small">
      Change who plays in Rotation, or how you play in Strategy.
      {differs && (
        <>
          {" "}
          Predictions shows <Src k="win">{pct(before, 1)}</Src>
          {because
            ? `, because ${nameList(absent)} ${one ? "is" : "are"} not on the injury report. This plan counts ${one ? "him" : "them"} out: ${one ? "he" : "they"} missed the last games.`
            : ": it expects the usual minutes of the last games."}
        </>
      )}
    </p>
  );
}
