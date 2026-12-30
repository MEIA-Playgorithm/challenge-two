import { useMemo, useState } from "react";
import { postSubstitutions, type GamePlayers, type PlanRequest, type PlanResult } from "../api";
import { GameClock } from "../components/GameClock";
import { Timeline } from "../components/Timeline";
import { Await, Empty, Segmented, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { lastName, nameList } from "../lib/format";
import { benchChanges, clockText } from "../lib/subs";
import { useReplay } from "../state/replay";
import { PlanWhy } from "./PlanWhy";

const NORMAL = "balanced";
const SITUATION: Record<string, string> = { balanced: "Normal game", playmaking: "We need passing", rebounding: "We need rebounds" };

type Swap = { quarter: number; from: number; to: number; on: string[]; off: string[] };

// Where an order puts other players on court than the normal order. from and to are the minutes left in the quarter.
function swaps(normal: string[][], other: string[][], block: number): Swap[] {
  return other.flatMap((five, b) => {
    const left = 12 - ((b * block) % 12);
    const usual = normal[b] ?? [];
    const on = five.filter((id) => !usual.includes(id));
    return on.length ? [{ quarter: Math.floor((b * block) / 12) + 1, from: left, to: left - block, on, off: usual.filter((id) => !five.includes(id)) }] : [];
  });
}

// The Substitutions tab of the hub: the court at the chosen minute, and next to it who comes in and who goes out,
// the same order as a chart, or why the plan is what it is.
export function PlanSubs({ gameId, request, result, roster }: { gameId: string; request: PlanRequest; result: PlanResult; roster: GamePlayers }) {
  const { team } = useReplay();
  const subs = useResource(() => postSubstitutions(team.id, gameId, request), [team.id, gameId, JSON.stringify(request)]);
  const names = useMemo(() => new Map(roster.players.map((x) => [x.player_id, x])), [roster]);
  const [panel, setPanel] = useState<"changes" | "chart" | "why">("changes");
  const [situation, setSituation] = useState(NORMAL);
  const [minute, setMinute] = useState(0);
  const minutes = useMemo(() => new Map(result.plan?.minutes.map((m) => [m.player_id, m.minutes]) ?? []), [result]);
  const starters = useMemo(() => new Set(result.plan?.starters.map((s) => s.player_id) ?? []), [result]);

  const answer = subs.data;
  const failed = answer?.error ?? answer?.lock_error;
  const order = (name: string) => (failed ? undefined : (answer?.paths.find((p) => p.context === name) ?? answer?.paths[0])?.lineups);
  const lineups = order(situation);
  const normal = order(NORMAL);
  const block = lineups ? 48 / lineups.length : 4;
  const list = (ids: string[]) => nameList(ids.map((id) => lastName(names.get(id)?.name ?? id)));
  const changes = lineups ? benchChanges(lineups, block) : [];
  const different = lineups && normal ? swaps(normal, lineups, block) : [];
  const first = changes[0];

  return (
    <div className="hub-subs">
      {/* Loading and errors show here only, once. */}
      <section className="board" aria-label="Court at the chosen minute">
        <Await r={subs} what="the substitutions" slowNote="The app works out who plays in each part of the game.">
          {() =>
            lineups ? (
              <GameClock
                lineups={lineups}
                players={new Map([...names].map(([id, p]) => [id, { name: p.name, position: p.position ?? "" }]))}
                minute={minute}
                onMinute={setMinute}
              />
            ) : (
              <Empty title="No substitution order">{failed ?? "The app found no order for this plan. Change the rotation and try again."}</Empty>
            )
          }
        </Await>
      </section>
      <section className="board" aria-labelledby="order-h">
        <header className="subs-head">
          <h2 id="order-h">
            {panel === "why" ? "Why these players and minutes" : first ? `First change: Q${first.quarter}, ${first.left === 12 ? "at the start" : clockText(first)}` : "Substitutions"}
          </h2>
          <div className="right">
            <Segmented
              small
              label="Show"
              value={panel}
              onChange={setPanel}
              options={[
                { value: "changes", label: "In and out" },
                { value: "chart", label: "Minutes chart" },
                { value: "why", label: "Why this plan" },
              ]}
            />
          </div>
        </header>
        {panel === "why" ? (
          <PlanWhy gameId={gameId} request={request} result={result} solve={answer} />
        ) : (
          lineups && (
            <>
              <div className="bench-if">
                <span className="dim">What if?</span>
                <Segmented small label="What if" value={situation} onChange={setSituation} options={Object.entries(SITUATION).map(([value, label]) => ({ value, label }))} />
              </div>
              {situation !== NORMAL && (
                <div className="bench-diff" role="status">
                  {different.length === 0 ? (
                    <p>
                      <b>Nothing changes.</b> The normal order is also the best one here.
                    </p>
                  ) : (
                    <>
                      <p>
                        <b>
                          {different.length} of the {lineups.length} parts of the game change.
                        </b>{" "}
                        Everybody keeps his total minutes.
                      </p>
                      <ul>
                        {different.map((d) => (
                          <li key={`${d.quarter} ${d.from}`}>
                            <span className="dim num">
                              Q{d.quarter}, {d.from}:00 to {d.to}:00
                            </span>{" "}
                            <b className="mint">{list(d.on)}</b> instead of {list(d.off)}
                          </li>
                        ))}
                      </ul>
                    </>
                  )}
                </div>
              )}
              {panel === "changes" ? (
                <div className="scroll" tabIndex={0} role="region" aria-label="Changes by quarter">
                  <div className="bench-quarters">
                    {[1, 2, 3, 4].map((q) => (
                      <section key={q} aria-label={`Quarter ${q}`}>
                        <h3>Q{q}</h3>
                        <ol>
                          {q === 1 && (
                            <li>
                              <button aria-pressed={minute < (first?.minute ?? 48)} onClick={() => setMinute(0)}>
                                <b className="num">Tip-off</b>
                                <span>{list(lineups[0] ?? [])}</span>
                              </button>
                            </li>
                          )}
                          {changes
                            .filter((c) => c.quarter === q)
                            .map((c) => {
                              const until = changes.find((x) => x.minute > c.minute)?.minute ?? 49;
                              return (
                                <li key={c.minute}>
                                  <button aria-pressed={minute >= c.minute && minute < until} onClick={() => setMinute(c.minute)}>
                                    <b className="num">{clockText(c)}</b>
                                    <span>
                                      <b className="mint">In</b> {list(c.in)}
                                    </span>
                                    <span>
                                      <b className="ball">Out</b> {list(c.out)}
                                    </span>
                                  </button>
                                </li>
                              );
                            })}
                        </ol>
                      </section>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="scroll" tabIndex={0} role="region" aria-label="Minutes chart">
                  <Timeline
                    lineups={lineups}
                    players={[...minutes.keys()].map((id) => ({ id, name: names.get(id)?.name ?? id }))}
                    starters={starters}
                    minutes={minutes}
                    selected={Math.min(lineups.length - 1, Math.floor(minute / block))}
                    onSelect={(b) => setMinute(b * block)}
                  />
                </div>
              )}
              <p className="faint bench-note">
                {panel === "chart" ? "Green: on court. › marks where he comes in. The times are minutes left in the quarter. " : "Click a change to see it on the court. "}
                The order <Src k="mdp">follows the habits of real coaches</Src> and avoids long spells. It does not know about fouls or injuries.
              </p>
            </>
          )
        )}
      </section>
    </div>
  );
}
