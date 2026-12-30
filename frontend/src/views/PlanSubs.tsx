import { useMemo, useState } from "react";
import { postSubstitutions, type GamePlayers, type PlanRequest, type PlanResult } from "../api";
import { GameClock } from "../components/GameClock";
import { Timeline } from "../components/Timeline";
import { Await, Empty, Segmented, Src, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { useReplay } from "../state/replay";
import { PlanWhy } from "./PlanWhy";

const CONTEXT_LABEL: Record<string, string> = { balanced: "Balanced", playmaking: "Need passing", rebounding: "Need rebounds" };

// The Substitutions tab of the hub: the court at the chosen minute, and next to it the MDP substitution order
// of the plan shown, or why the plan is what it is.
export function PlanSubs({ gameId, request, result, roster }: { gameId: string; request: PlanRequest; result: PlanResult; roster: GamePlayers }) {
  const { team } = useReplay();
  const subs = useResource(() => postSubstitutions(team.id, gameId, request), [team.id, gameId, JSON.stringify(request)]);
  const names = useMemo(() => new Map(roster.players.map((x) => [x.player_id, x])), [roster]);
  const [panel, setPanel] = useState<"order" | "why">("order");
  const [context, setContext] = useState("balanced");
  const [minute, setMinute] = useState(0);
  const minutes = useMemo(() => new Map(result.plan?.minutes.map((m) => [m.player_id, m.minutes]) ?? []), [result]);
  const starters = useMemo(() => new Set(result.plan?.starters.map((s) => s.player_id) ?? []), [result]);

  const answer = subs.data;
  const failed = answer?.error ?? answer?.lock_error;
  const lineups = failed ? undefined : (answer?.paths.find((p) => p.context === context) ?? answer?.paths[0])?.lineups;

  return (
    <div className="hub-subs">
      {/* Loading and errors show here only, once. */}
      <section className="board" aria-label="Court at the chosen minute">
        <Await r={subs} what="the substitution order" slowNote="The MDP solves every quarter exactly.">
          {() =>
            lineups ? (
              <GameClock
                lineups={lineups}
                players={new Map([...names].map(([id, p]) => [id, { name: p.name, position: p.position ?? "" }]))}
                minute={minute}
                onMinute={setMinute}
              />
            ) : (
              <Empty title="No MDP plan">{failed ?? "The MDP returned no lineups."}</Empty>
            )
          }
        </Await>
      </section>
      <section className="board" aria-labelledby="order-h">
        <header className="subs-head">
          <h2 id="order-h" className="sr-only">
            {panel === "order" ? "Substitution order" : "Why this plan"}
          </h2>
          <Segmented
            label="Panel"
            value={panel}
            onChange={setPanel}
            options={[
              { value: "order", label: "Substitution order" },
              { value: "why", label: "Why this plan" },
            ]}
          />
          {panel === "order" && (
            <div className="right">
              <span className="dim">
                <Term k="context">Context</Term>
              </span>
              <Segmented small label="Game context" value={context} onChange={setContext} options={Object.entries(CONTEXT_LABEL).map(([value, label]) => ({ value, label }))} />
            </div>
          )}
        </header>
        {panel === "why" ? (
          <PlanWhy gameId={gameId} request={request} result={result} names={names} solve={answer} />
        ) : (
          answer &&
          lineups && (
            <>
              <div className="scroll" tabIndex={0} role="region" aria-label="Substitution order">
                <Timeline
                  lineups={lineups}
                  players={[...minutes.keys()].map((id) => ({ id, name: names.get(id)?.name ?? id }))}
                  starters={starters}
                  minutes={minutes}
                  selected={Math.min(lineups.length - 1, Math.floor(minute / (48 / lineups.length)))}
                  onSelect={(b) => setMinute(b * (48 / lineups.length))}
                />
              </div>
              <p className="faint" style={{ fontSize: 13, marginTop: 6, lineHeight: 1.3 }}>
                <Src k="mdp">4-minute blocks</Src> in the usual order of real coaches, › marks where a player enters. Expected value{" "}
                <Src k="mdp" extra="Sum over the 4 quarters, each from a balanced start.">
                  {answer.expected_value.toFixed(1)}
                </Src>
                .
              </p>
            </>
          )
        )}
      </section>
    </div>
  );
}
