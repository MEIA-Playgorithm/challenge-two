import { useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { postHorizon, type Effort, type HorizonPlan, type PlanRequest } from "../api";
import { Await, Segmented, Src, Term } from "../components/ui";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { useResource } from "../hooks/useResource";
import { day, lastName, pct } from "../lib/format";
import { useReplay } from "../state/replay";
import { PlanRest } from "./PlanRest";

const GAMES = 3;
const STRATEGY_LABEL = { mdp: "Best plan for the goal", closest_game: "Push the closest game", game_by_game: "Game by game" } as const;
const STRATEGY_NOTE = {
  mdp: "the effort follows the results; the table shows the more likely result of each game",
  closest_game: "the most effort for the game nearest to 50%, inside the rules",
  game_by_game: "in each game, the most effort that the rules allow",
} as const;
const EFFORT_LABEL: Record<Effort, string> = { light: "Light", normal: "Normal", push: "Push" };
const TIE = 0.01; // under 1 point of goal chance, the plans are a tie

type HorizonProps = { gameId: string; request: PlanRequest; planLabel: string; onUseCaps: (caps: Record<string, number>) => void; onRestTonight: (ids: string[]) => void };

// The Next games tab. Who rests and when comes first, because a missing player moves the win chance more than the
// effort. The efforts load only when the coach opens them.
export function PlanHorizon(props: HorizonProps) {
  const [topic, setTopic] = useState<"rest" | "effort">("rest");
  const choice = (
    <Segmented
      label="Question"
      value={topic}
      onChange={setTopic}
      options={[
        { value: "rest", label: "Rest nights" },
        { value: "effort", label: "Effort" },
      ]}
    />
  );
  return topic === "rest" ? <PlanRest {...props} choice={choice} /> : <PlanEffort {...props} choice={choice} />;
}

// The next games planned together: an effort for each game inside one minute budget, and a win goal.
// Game 1 uses the choices of the plan shown in the hub. Its effort can become minute caps for tonight's plan.
function PlanEffort({ gameId, request, planLabel, onUseCaps, choice }: HorizonProps & { choice: ReactNode }) {
  const { team, games, played } = useReplay();
  const left = Math.max(1, Math.min(GAMES, games.length - played));
  // The goal lives in the address, so it survives a move to the Rotation tab and back.
  const [params, setParams] = useSearchParams();
  const target = Math.max(1, Math.min(Number(params.get("goal")) || 2, left));
  const setTarget = (t: number) =>
    setParams(
      (p) => {
        p.set("goal", String(t));
        return p;
      },
      { replace: true },
    );
  const req = { games: GAMES, target: Math.min(target, left), locks: request.locks, profile: request.profile, max_rotation: request.max_rotation };
  const plan = useResource(() => postHorizon(team.id, gameId, req), [team.id, gameId, JSON.stringify(req)]);
  return (
    <Await r={plan} what={`the next ${left} games`} slowNote="The planner plans every game at 3 efforts.">
      {(h) => <Horizon h={h} target={req.target} setTarget={setTarget} planLabel={planLabel} onUseCaps={onUseCaps} choice={choice} />}
    </Await>
  );
}

// The MDP policy in words: tonight's effort, then each later game after each number of wins.
function policyText(h: HorizonPlan): string {
  return h.games
    .map((g, i) => {
      const cases = h.strategies[0]!.policy.filter((p) => p.game_id === g.game_id).sort((a, b) => b.wins - a.wins);
      const efforts = [...new Set(cases.map((c) => c.effort))];
      const label = i === 0 ? "Tonight" : `Game ${i + 1}`;
      if (efforts.length === 1) return `${label}: ${efforts[0]}${i === 0 ? "" : " in every case"}.`;
      const after = (wins: number) => (i === 1 ? (wins ? "a win" : "a loss") : wins === 0 ? "no wins" : wins === 1 ? "1 win" : `${wins} wins`);
      return `${label}: ${efforts.map((e) => `${e} after ${cases.filter((c) => c.effort === e).map((c) => after(c.wins)).join(" or ")}`).join(", ")}.`;
    })
    .join(" ");
}

function Horizon({ h, target, setTarget, planLabel, onUseCaps, choice }: { choice: ReactNode; h: HorizonPlan; target: number; setTarget: (t: number) => void; planLabel: string; onUseCaps: (caps: Record<string, number>) => void }) {
  const { opponent } = useReplay();
  const [shown, setShown] = useState(0);
  const [view, setView] = useState<"games" | "ways" | "minutes">("games");
  const s = h.strategies[shown] ?? h.strategies[0]!;
  const best = h.strategies[0]!;
  const runnerUp = h.strategies.slice(1).reduce((a, b) => (b.target_probability > a.target_probability ? b : a));
  const tie = best.target_probability - runnerUp.target_probability < TIE;
  const totals = new Map(h.players.map((p) => [p.player_id, s.games.reduce((a, g) => a + (g.minutes.find((m) => m.player_id === p.player_id)?.minutes ?? 0), 0)]));
  const rows = [...h.players].sort((a, b) => (totals.get(b.player_id) ?? 0) - (totals.get(a.player_id) ?? 0));
  const tonight = best.games[0]!;
  const cap = Math.max(...Object.values(h.caps));
  const n = h.games.length;

  return (
    <div className="hub-horizon">
      <section className="board" aria-labelledby="hz-h">
        <header>
          <h2 id="hz-h">Next {n === 1 ? "game: the last of the season" : `${n} games`}</h2>
          <span className="note">
            {n === 1 ? "No budget limit with 1 game left" : `One budget: ${h.budget} minutes per player, ${h.back_to_back_budget} over a back-to-back`}
          </span>
          {n > 1 && (
            <div className="right">
              <Segmented
                small
                label="Win goal"
                value={String(target)}
                onChange={(v) => setTarget(Number(v))}
                options={Array.from({ length: n }, (_, i) => String(i + 1)).map((v) => ({ value: v, label: `Win ${v}+` }))}
              />
            </div>
          )}
        </header>
        <div className="hz-bar">
          {choice}
          <Segmented
            label="View"
            value={view}
            onChange={setView}
            options={[
              { value: "games", label: "The games" },
              { value: "ways", label: "Three ways" },
              { value: "minutes", label: "Minutes" },
            ]}
          />
          {view === "minutes" && (
            <>
              <Segmented
                small
                label="Strategy"
                value={String(shown)}
                onChange={(v) => setShown(Number(v))}
                options={h.strategies.map((x, i) => ({ value: String(i), label: STRATEGY_LABEL[x.name] }))}
              />
              <button className="btn small" onClick={() => onUseCaps(h.caps)} aria-describedby="caps-why">
                Use tonight's effort as caps
              </button>
            </>
          )}
        </div>
        {view === "games" ? (
          <>
            <div className="hz-games">
              {h.games.map((g, i) => {
                const opp = opponent(g.opponent_id);
                return (
                  <div key={g.game_id} className="hz-game">
                    <span className="hz-when">
                      <span className="faint">
                        {i === 0 ? "Tonight" : `Game ${i + 1}`}, {day(g.date)}
                      </span>
                      <b className="with-media">
                        {g.home ? "vs" : "at"} <TeamLogo id={g.opponent_id} size={22} /> {opp.city}
                      </b>
                    </span>
                    <span className="num">
                      Win model <Src k={i === 0 ? "win" : "winHorizon"}>{pct(g.win_chance)}</Src>, with the plan{" "}
                      <Src k={i === 0 ? "winPlan" : "winHorizon"} extra="With the effort of the best plan for the goal.">
                        <b>{pct(best.games[i]!.win_probability)}</b>
                      </Src>
                    </span>
                    <span className="faint num" style={{ fontSize: 12 }}>
                      <Src k="horizon" extra="Win chance with the plan of each effort.">
                        {Object.entries(EFFORT_LABEL)
                          .map(([effort, label]) => {
                            const p = g.effort_chances[effort as Effort];
                            return `${label} ${p === null ? "-" : pct(p, 1)}`;
                          })
                          .join(", ")}
                      </Src>
                    </span>
                    <span style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      {g.back_to_back && <span className="badge warn">Back-to-back</span>}
                      {n > 1 && (
                        <Src k="goal" extra="Swing: the chance of the goal if this game is won, minus if it is lost.">
                          <span className="badge info">this game moves the goal by {Math.round(g.swing * 100)}%</span>
                        </Src>
                      )}
                    </span>
                  </div>
                );
              })}
            </div>
            <div className="hz-reading">
              <p>
                {tie ? (
                  <>
                    The ways to spend the minutes are a <b>tie</b> for this goal: <Src k="goal">{pct(best.target_probability, 1)}</Src> against {pct(runnerUp.target_probability, 1)} to win {target} or more.
                    {n === 1 ? " Choose the effort for the players, not for the goal." : " Choose the efforts for the rest of the players, not for the goal."}
                  </>
                ) : (
                  <>
                    <b>{STRATEGY_LABEL.mdp}</b> gives{" "}
                    <Src k="goal">
                      <b className="mint">{pct(best.target_probability, 1)}</b>
                    </Src>{" "}
                    to win {target} or more of the {n} games ({best.expected_wins.toFixed(2)} expected wins), against {pct(runnerUp.target_probability, 1)} for{" "}
                    {STRATEGY_LABEL[runnerUp.name].toLowerCase()}.
                  </>
                )}
              </p>
              {!tie && <p>{policyText(h)}</p>}
              <p className="faint" style={{ fontSize: 13 }}>
                Tonight uses the locks, priorities and rotation size of {planLabel}. Later games read nothing after the replay point and use the same players and forecasts as tonight. Games count as
                independent. The <Term k="mdp">MDP</Term> solved {h.states.toLocaleString("en")} states.
              </p>
            </div>
          </>
        ) : view === "ways" ? (
          <>
            <p className="dim" style={{ fontSize: 13 }}>
              With the <Term k="effort">effort</Term> of each game
            </p>
            <table className="table fold">
              <thead>
                <tr>
                  <th>Strategy</th>
                  {h.games.map((g) => (
                    <th key={g.game_id} className="r">
                      <span className="with-media">
                        <TeamLogo id={g.opponent_id} size={18} />
                        {opponent(g.opponent_id).abbr}
                      </span>
                    </th>
                  ))}
                  <th className="r">
                    <Src k="horizon">Expected wins</Src>
                  </th>
                  <th className="r">
                    <Src k="goal">Goal</Src>
                  </th>
                </tr>
              </thead>
              <tbody>
                {h.strategies.map((x, i) => (
                  <tr key={x.name}>
                    <td>
                      {STRATEGY_LABEL[x.name]} {i === 0 && <span className={`badge ${tie ? "info" : "ok"}`}>{tie ? "Tie" : "Recommended"}</span>}
                      <div className="sub">{STRATEGY_NOTE[x.name]}</div>
                    </td>
                    {x.games.map((g, k) => (
                      <td key={g.game_id} className="r num" data-label={opponent(h.games[k]!.opponent_id).abbr}>
                        {pct(g.win_probability)}
                        <div className="sub">{EFFORT_LABEL[g.effort]}</div>
                      </td>
                    ))}
                    <td className="r num" data-label="Expected wins">{x.expected_wins.toFixed(2)}</td>
                    <td data-label="Goal" className={`r num${i === 0 && !tie ? " mint" : ""}`}>{pct(x.target_probability, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        ) : (
          <>
            <p id="caps-why" className="faint" style={{ fontSize: 12, marginBottom: 6 }}>
              The caps button lets each player play at most {cap} minutes tonight, the {EFFORT_LABEL[tonight.effort]} effort of the best plan for the goal.
              {Object.values(h.caps).includes(0) && " A player who rests for load management gets 0."}
              {tie && " The efforts are a tie for the goal, so these caps save minutes and do not raise the chance."} Refresh on the Rotation tab to see the win chance.
            </p>
            <div className="scroll" tabIndex={0} role="region" aria-label="Minutes by player">
              <table className="table fold">
                <thead>
                  <tr>
                    <th>Player</th>
                    {h.games.map((g) => (
                      <th key={g.game_id} className="r">
                        {day(g.date, false)}
                      </th>
                    ))}
                    <th>
                      Total <span className="faint">of {h.budget}</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((p) => {
                    const total = totals.get(p.player_id) ?? 0;
                    return (
                      <tr key={p.player_id} className={total === 0 ? "muted" : undefined}>
                        <td>
                          <div className="player-cell">
                            <PlayerAvatar id={p.player_id} size={30} label={p.name} />
                            <div>
                              <Link className="name" to={`/season/player/${p.player_id}`}>
                                {lastName(p.name)}
                              </Link>
                              {p.load_managed && (
                                <div className="sub">
                                  <Term k="loadManaged">Load managed</Term>: {p.load_managed}
                                </div>
                              )}
                            </div>
                          </div>
                        </td>
                        {s.games.map((g, k) => {
                          const m = g.minutes.find((x) => x.player_id === p.player_id)?.minutes;
                          const rest = g.resting.includes(p.player_id);
                          return (
                            <td key={g.game_id} data-label={day(h.games[k]!.date, false)} className={`r num${rest ? " ball" : ""}`}>
                              {m ?? (rest ? "Rest" : "-")}
                            </td>
                          );
                        })}
                        <td className="num" data-label="Total" style={{ whiteSpace: "nowrap" }}>
                          <span className="mins" aria-hidden="true">
                            <span style={{ width: `${(total / h.budget) * 100}%` }} />
                          </span>{" "}
                          <b>{total}</b>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
