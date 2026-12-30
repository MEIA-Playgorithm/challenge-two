import { useState } from "react";
import type { GamePlayers, GameRead, Lock, PlanScore } from "../api";
import { AddPlayer } from "../components/AddPlayer";
import { Court } from "../components/Court";
import { MinutesTable } from "../components/PlanControls";
import { Empty, Segmented, Term } from "../components/ui";
import type { PlanDraft } from "../state/replay";
import { PlanB } from "./PlanB";
import { POSITION } from "../lib/format";

type Props = {
  gameId: string;
  shown: { score: PlanScore };
  before: PlanScore | null; // the plan that the shown plan is compared with
  draft: PlanDraft;
  setDraft: (f: (d: PlanDraft) => PlanDraft) => void;
  setLock: (id: string, lock: Lock | "free") => void;
  dirty: boolean;
  read: GameRead;
  roster: GamePlayers;
};

// The Rotation tab of the hub: the starting five on the court and the minutes of each player, with his lock.
export function PlanRotation({ gameId, shown, before, draft, setDraft, setLock, dirty, read, roster }: Props) {
  const [left, setLeft] = useState<"five" | "planb">("five");
  return (
      <div className="hub-rotation">
        <section className="board" aria-labelledby="five-h">
          <header>
            <h2 id="five-h">{left === "five" ? <Term k="startingFive">Starting five</Term> : <Term k="planB">If he cannot play</Term>}</h2>
          </header>
          <div className="hz-bar">
            <Segmented
              small
              label="Show"
              value={left}
              onChange={setLeft}
              options={[
                { value: "five", label: "Starting five" },
                { value: "planb", label: "Backup plans" },
              ]}
            />
          </div>
          {left === "five" ? (
            <>
              <div className={dirty ? "plot stale" : "plot"}>
                <StartingFive score={shown.score} roster={roster} />
              </div>
              {dirty && <p className="note-stale">This is the five before your changes. Press Update the plan.</p>}
            </>
          ) : (
            <PlanB gameId={gameId} request={shown.score.request} locks={draft.locks} setLock={setLock} roster={roster} />
          )}
        </section>
        <section className="board" aria-labelledby="rot-h">
          <header>
            <h2 id="rot-h">Who plays, and how long</h2>
          </header>
          <p className="dim plan-small">
            <Term k="lock">Your choice</Term>: <b>Auto</b>, the app decides. <b>Starter</b>, he starts. <b>Out</b>, he does not play.
          </p>
          <label className="slider-row plan-size">
            <span>Use at most</span>
            <input
              type="range"
              min={read.smallest_rotation ?? 5}
              max={12}
              value={draft.max_rotation}
              aria-valuetext={`${draft.max_rotation} players`}
              onChange={(e) => setDraft((d) => ({ ...d, max_rotation: Number(e.target.value) }))}
            />
            <b className="num">{draft.max_rotation} players</b>
          </label>
          {draft.max_rotation <= (read.smallest_rotation ?? 5) && <p className="faint plan-small">With fewer players, nobody could rest enough to fill the game.</p>}
          {Object.keys(draft.caps).length > 0 && (
            <p className="faint plan-small">
              This plan has a minute limit for each player.{" "}
              <button className="linklike" onClick={() => setDraft((d) => ({ ...d, caps: {} }))}>
                Remove the limits
              </button>
            </p>
          )}
          <AddPlayer
            gameId={gameId}
            roster={roster}
            added={roster.players.filter((p) => p.joined && draft.locks[p.player_id]).map((p) => p.player_id)}
            waiting={dirty}
            setLock={setLock}
          />
          <MinutesTable result={shown.score.result} before={before?.result ?? null} applied={shown.score.request.locks} dirty={dirty} locks={draft.locks} setLock={setLock} roster={roster} />
        </section>
      </div>
  );
}

function StartingFive({ score, roster }: { score: PlanScore; roster: GamePlayers }) {
  const plan = score.result.plan;
  if (!plan) return <Empty title="No plan">{score.result.lock_error}</Empty>;
  const names = new Map(roster.players.map((p) => [p.player_id, p]));
  return (
    <Court
      label={`Starting five: ${plan.starters.map((s) => `${names.get(s.player_id)?.name ?? s.player_id} as ${POSITION[s.slot] ?? s.slot}`).join(", ")}`}
      starters={plan.starters.map((s) => ({
        id: s.player_id,
        name: names.get(s.player_id)?.name ?? s.player_id,
        slot: s.slot,
        position: names.get(s.player_id)?.position ?? "",
        minutes: plan.minutes.find((m) => m.player_id === s.player_id)?.minutes ?? 0,
      }))}
    />
  );
}
