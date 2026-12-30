import { useState } from "react";
import type { GamePlayers, GameRead, Lock, PlanScore } from "../api";
import { Court } from "../components/Court";
import { MinutesTable } from "../components/PlanControls";
import { Empty, Segmented, Src, Term } from "../components/ui";
import type { PlanDraft } from "../state/replay";
import { PlanB } from "./PlanB";

type Props = {
  gameId: string;
  shown: { label: string; score: PlanScore };
  draft: PlanDraft;
  setDraft: (f: (d: PlanDraft) => PlanDraft) => void;
  setLock: (id: string, lock: Lock | "free") => void;
  dirty: boolean;
  read: GameRead;
  roster: GamePlayers;
};

// The Rotation tab of the hub: the starting five on the court and the minutes of each player, with his lock.
export function PlanRotation({ gameId, shown, draft, setDraft, setLock, dirty, read, roster }: Props) {
  const [left, setLeft] = useState<"five" | "planb">("five");
  return (
      <div className="hub-rotation">
        <section className="board" aria-labelledby="five-h">
          <header>
            <h2 id="five-h">{left === "five" ? <Term k="startingFive">Starting five</Term> : <Term k="planB">Plan B</Term>}</h2>
            <span className="note">
              <Src k="plan">{shown.label}</Src>
            </span>
          </header>
          <div className="hz-bar">
            <Segmented
              small
              label="Show"
              value={left}
              onChange={setLeft}
              options={[
                { value: "five", label: "Starting five" },
                { value: "planb", label: "If he is out" },
              ]}
            />
          </div>
          {left === "five" ? (
            <>
              <div className={dirty ? "plot stale" : "plot"}>
                <StartingFive score={shown.score} roster={roster} />
              </div>
              {dirty && <p className="note-stale">Out of date: refresh to see the new starting five.</p>}
            </>
          ) : (
            <PlanB gameId={gameId} request={shown.score.request} locks={draft.locks} setLock={setLock} roster={roster} />
          )}
        </section>
        <section className="board" aria-labelledby="rot-h">
          <header>
            <h2 id="rot-h">Rotation</h2>
            <span className="note">
              <Term k="lock">Lock</Term> players, then refresh
            </span>
          </header>
          <label className="slider-row">
            <span>Most players in the rotation</span>
            <input
              type="range"
              min={read.smallest_rotation ?? 5}
              max={12}
              value={draft.max_rotation}
              aria-valuetext={`${draft.max_rotation} players`}
              onChange={(e) => setDraft((d) => ({ ...d, max_rotation: Number(e.target.value) }))}
            />
            <b className="num">{draft.max_rotation}</b>
          </label>
          <p className="faint" style={{ fontSize: 12, margin: "-6px 0 10px" }}>
            From {read.smallest_rotation ?? 5}: fewer players cannot fill 240 minutes inside their minute caps.
            {Object.keys(draft.caps).length > 0 && (
              <>
                {" "}
                Minute caps from the 3-game plan apply.{" "}
                <button className="linklike" onClick={() => setDraft((d) => ({ ...d, caps: {} }))}>
                  Remove them
                </button>
              </>
            )}
          </p>
          <MinutesTable result={shown.score.result} locks={draft.locks} setLock={setLock} roster={roster} />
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
      label={`Starting five: ${plan.starters.map((s) => `${names.get(s.player_id)?.name ?? s.player_id} as ${s.slot}`).join(", ")}`}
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
