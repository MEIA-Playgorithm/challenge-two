import { useState } from "react";
import type { GamePlayers, GameRead, Lock, PlanScore } from "../api";
import { AddPlayer } from "../components/AddPlayer";
import { MinutesTable } from "../components/PlanControls";
import { PlayerTiles } from "../components/PlayerTiles";
import { Segmented, Src, Term } from "../components/ui";
import type { PlanDraft } from "../state/replay";
import { PlanB } from "./PlanB";
import { EachPlayer } from "./PlanWhy";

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

// The Rotation tab of the hub: the starting five on the court, the others next to it, and the choice for each player.
export function PlanRotation({ gameId, shown, before, draft, setDraft, setLock, dirty, read, roster }: Props) {
  const [look, setLook] = useState<"court" | "list" | "why" | "planb">("court");
  const smallest = read.smallest_rotation ?? 5;
  const props = { result: shown.score.result, before: before?.result ?? null, applied: shown.score.request.locks, dirty, locks: draft.locks, setLock, roster };
  const tools = (
    <div className="rot-tools">
      <label className="slider-row plan-size">
        <span>Use at most</span>
        <input
          type="range"
          min={smallest}
          max={12}
          value={draft.max_rotation}
          aria-valuetext={`${draft.max_rotation} players`}
          onChange={(e) => setDraft((d) => ({ ...d, max_rotation: Number(e.target.value) }))}
        />
        <b className="num">{draft.max_rotation} players</b>
      </label>
      {draft.max_rotation <= smallest && <p className="faint plan-small">With fewer players, nobody could rest enough to fill the game.</p>}
      <AddPlayer
        gameId={gameId}
        roster={roster}
        added={roster.players.filter((p) => p.joined && draft.locks[p.player_id]).map((p) => p.player_id)}
        waiting={dirty}
        setLock={setLock}
      />
    </div>
  );
  return (
    <section className="board rotation" aria-labelledby="rot-h">
      <header>
        <h2 id="rot-h">{look === "court" && !shown.score.result.plan ? "Choose who can play" : look === "court" ? "Press a player to change him" : look === "list" ? "Minutes of each player" : look === "why" ? "Why these minutes" : <Term k="planB">If he cannot play</Term>}</h2>
        {look === "court" && shown.score.result.plan && (
          <p className="tile-key">
            <span>
              <i /> Minutes in the plan
            </span>
            <span>
              <u /> <Src k="minutes">What he usually gets</Src>
            </span>
          </p>
        )}
        <div className="right">
          <Segmented
            small
            label="Show"
            value={look}
            onChange={setLook}
            options={[
              { value: "court", label: "Court" },
              { value: "list", label: "List" },
              { value: "why", label: "Why" },
              { value: "planb", label: "If he cannot play" },
            ]}
          />
        </div>
      </header>
      {(look === "court" || look === "list") && (
        <p className="dim plan-small">
          <Term k="lock">Your choice</Term>: <b>App decides</b>, nothing fixed. <b>Starts</b>, he starts. <b>Out</b>, he does not play.
        </p>
      )}
      {look === "planb" ? (
        <PlanB gameId={gameId} request={shown.score.request} locks={draft.locks} setLock={setLock} roster={roster} />
      ) : look === "why" ? (
        <div className="scroll" tabIndex={0} role="region" aria-label="Why these minutes">
          {shown.score.result.plan ? <EachPlayer result={shown.score.result} request={shown.score.request} /> : <p className="dim">There is no plan to explain yet.</p>}
        </div>
      ) : look === "list" ? (
        <MinutesTable {...props} />
      ) : shown.score.result.plan ? (
        <PlayerTiles
          {...props}
          caps={draft.caps}
          clearCaps={() => setDraft((d) => ({ ...d, caps: {} }))}
          setCap={(id, most) =>
            setDraft((d) => {
              const caps = { ...d.caps };
              if (most === null) delete caps[id];
              else caps[id] = most;
              return { ...d, caps };
            })
          }
          tools={tools}
        />
      ) : (
        <MinutesTable {...props} />
      )}
    </section>
  );
}
