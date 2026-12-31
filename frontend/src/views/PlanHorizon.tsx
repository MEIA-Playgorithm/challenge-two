import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { postHorizon, type Effort, type HorizonPlan, type PlanRequest } from "../api";
import { EFFORT_GAMES, EFFORT_GOAL, horizonRequest } from "../lib/requests";
import { Bones } from "../components/Bones";
import { Await, Empty, Segmented, Src, Term } from "../components/ui";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { useResource } from "../hooks/useResource";
import { day, lastName, nameList, pct } from "../lib/format";
import { planInWords } from "../lib/plans";
import { gameColors } from "../lib/teams";
import { useReplay } from "../state/replay";
import { PlanRest } from "./PlanRest";

const GAMES = EFFORT_GAMES;
const STRATEGY_LABEL = { mdp: "Adjust after each result", closest_game: "Push in the closest game", game_by_game: "Play each game to win" } as const;
const STRATEGY_NOTE = {
  mdp: "the limit of the next game depends on the wins so far",
  closest_game: "the most minutes go to the game nearest to 50%",
  game_by_game: "in each game, as many minutes as the total allows",
} as const;
const EFFORT_LABEL: Record<Effort, string> = { light: "Light", normal: "Normal", push: "Push" };
// The most minutes of a player at each effort. The API does not send them: keep them equal to efforts in backend/config.yaml.
const EFFORT_MINUTES: Record<Effort, number> = { light: 28, normal: 32, push: 36 };
const TIE = 0.01; // under 1 point of chance, the ways are about the same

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
        { value: "rest", label: "Nights off" },
        { value: "effort", label: "Minutes limit" },
      ]}
    />
  );
  const { games, played } = useReplay();
  const planLabel = planInWords(props.planLabel);
  if (games.length - played <= 1)
    return (
      <div className="hub-horizon">
        <section className="board" aria-label="Next games">
          <Empty title="This is the last game of the season">There is no next game to save a player for.</Empty>
        </section>
      </div>
    );
  // The choice stays in place when the question changes, so the keyboard keeps its focus and a slow answer does not hide it.
  return (
    <div className="hub-horizon">
      <section className="board" aria-label="Next games">
        <div className="hz-bar">{choice}</div>
        {topic === "rest" ? <PlanRest {...props} planLabel={planLabel} /> : <PlanEffort {...props} planLabel={planLabel} />}
      </section>
    </div>
  );
}

// The next games planned together: an effort for each game inside one minute budget, and a win goal.
// Game 1 uses the choices of the plan shown in the hub. Its effort can become minute caps for tonight's plan.
function PlanEffort({ gameId, request, planLabel, onUseCaps }: HorizonProps) {
  const { team, games, played } = useReplay();
  const left = Math.max(1, Math.min(GAMES, games.length - played));
  // The goal lives in the address, so it survives a move to the Rotation tab and back.
  const [params, setParams] = useSearchParams();
  const target = Math.max(1, Math.min(Number(params.get("goal")) || EFFORT_GOAL, left));
  const setTarget = (t: number) =>
    setParams(
      (p) => {
        p.set("goal", String(t));
        return p;
      },
      { replace: true },
    );
  const req = horizonRequest(request, target);
  const plan = useResource(() => postHorizon(team.id, gameId, req), [team.id, gameId, JSON.stringify(req)]);
  return (
    <Await r={plan} what={`the next ${left} games`} slowNote="The app plans every game with 3 limits on the minutes." frame={<Bones n={8} />}>
      {(h) => <Horizon h={h} target={req.target} setTarget={setTarget} planLabel={planLabel} onUseCaps={onUseCaps} />}
    </Await>
  );
}

// The best plan in words: the limit of tonight, then the one of each later game after each number of wins.
function policyText(h: HorizonPlan): string {
  return h.games
    .map((g, i) => {
      const cases = h.strategies[0]!.policy.filter((p) => p.game_id === g.game_id).sort((a, b) => b.wins - a.wins);
      const efforts = [...new Set(cases.map((c) => c.effort))];
      const label = i === 0 ? "Tonight" : `Game ${i + 1}`;
      const limit = (e: Effort) => `at most ${EFFORT_MINUTES[e]} minutes`;
      if (efforts.length === 1) return `${label}: ${limit(efforts[0]!)}.`;
      const after = (wins: number) => (i === 1 ? (wins ? "a win" : "a loss") : wins === 0 ? "no wins" : wins === 1 ? "1 win" : `${wins} wins`);
      return `${label}: ${efforts.map((e) => `${limit(e)} after ${cases.filter((c) => c.effort === e).map((c) => after(c.wins)).join(" or ")}`).join(", ")}.`;
    })
    .join(" ");
}

function Horizon({ h, target, setTarget, planLabel, onUseCaps }: { h: HorizonPlan; target: number; setTarget: (t: number) => void; planLabel: string; onUseCaps: (caps: Record<string, number>) => void }) {
  const { team, opponent } = useReplay();
  const [shown, setShown] = useState(0);
  const [view, setView] = useState<"games" | "ways" | "minutes">("games");
  const s = h.strategies[shown] ?? h.strategies[0]!;
  const best = h.strategies[0]!;
  const runnerUp = h.strategies.slice(1).reduce((a, b) => (b.target_probability > a.target_probability ? b : a));
  const tie = best.target_probability - runnerUp.target_probability < TIE;
  const totals = new Map(h.players.map((p) => [p.player_id, s.games.reduce((a, g) => a + (g.minutes.find((m) => m.player_id === p.player_id)?.minutes ?? 0), 0)]));
  // Who gets no minutes in any game, and no night off, is no news here.
  const rows = h.players.filter((p) => (totals.get(p.player_id) ?? 0) > 0 || s.games.some((g) => g.resting.includes(p.player_id))).sort((a, b) => (totals.get(b.player_id) ?? 0) - (totals.get(a.player_id) ?? 0));
  // The limit does not move the win chance of any game.
  const flat = h.games.every((g) => {
    const known = Object.values(g.effort_chances).filter((c) => c !== null);
    return Math.max(...known) - Math.min(...known) < TIE;
  });
  const cap = Math.max(...Object.values(h.caps));
  const n = h.games.length;
  const goal = n === 1 ? "win the last game" : target === n ? (n === 2 ? "win both games" : `win all ${n} games`) : `win at least ${target} of the next ${n}`;
  // 36 minutes is the limit of every plan, so there is nothing to set unless a player rests.
  const extra = cap < EFFORT_MINUTES.push || Object.values(h.caps).includes(0);
  const use = extra && (
    <button className="btn small primary" onClick={() => onUseCaps(h.caps)}>
      Limit everybody to {cap} minutes tonight
    </button>
  );

  return (
    <>
          {n > 1 && (
            <span className="bench-goal">
              <span className="dim">Goal: win at least</span>
              <Segmented
                small
                label="Games to win, at least"
                value={String(target)}
                onChange={(v) => setTarget(Number(v))}
                options={Array.from({ length: n }, (_, i) => String(i + 1)).map((v) => ({ value: v, label: v }))}
              />
              <span className="dim">of {n}</span>
            </span>
          )}
        <div className="bench-answer" role="status">
          <p className="bench-big">{tie ? (cap < EFFORT_MINUTES.push ? `Save legs tonight: at most ${cap} minutes each` : flat ? "More minutes hardly raise your chance" : "Share the minutes as you like") : `Tonight, nobody plays more than ${cap} minutes`}</p>
          <p>
            Your chance to {goal} is{" "}
            <Src k="goal">
              <b>{pct(best.target_probability)}</b>
            </Src>
            {tie ? <>, about the same in the 3 ways to share the minutes.</> : <>, against {pct(runnerUp.target_probability)} for the next best way.</>}
          </p>
          {!tie && <p>{policyText(h)}</p>}
        </div>
        <div className="hz-bar">
          <Segmented
            small
            label="View"
            value={view}
            onChange={setView}
            options={[
              { value: "games", label: "Each game" },
              { value: "ways", label: "Compare 3 ways" },
              { value: "minutes", label: "Minutes of each player" },
            ]}
          />
          {view === "minutes" && (
            <Segmented
              small
              label="Way to share the minutes"
              value={String(shown)}
              onChange={(v) => setShown(Number(v))}
              options={h.strategies.map((x, i) => ({ value: String(i), label: STRATEGY_LABEL[x.name] }))}
            />
          )}
        </div>
        {view === "games" ? (
          <>
            <div className="hz-games">
              {h.games.map((g, i) => {
                const opp = opponent(g.opponent_id);
                const chances = (Object.keys(EFFORT_LABEL) as Effort[]).filter((e) => g.effort_chances[e] !== null).map((e) => ({ effort: e, chance: g.effort_chances[e]! }));
                const resting = best.games[i]!.resting.map((id) => lastName(h.players.find((p) => p.player_id === id)?.name ?? id));
                return (
                  <div key={g.game_id} className="hz-game" style={gameColors(team.id, g.opponent_id)}>
                    <span className="hz-when">
                      <span className="dim">
                        {i === 0 ? "Tonight" : `Game ${i + 1}`}, {day(g.date)}
                      </span>
                      <b className="with-media">
                        {g.home ? "vs" : "at"} <TeamLogo id={g.opponent_id} size={22} /> {opp.city}
                      </b>
                    </span>
                    <span>
                      <Src k={i === 0 ? "winPlan" : "winHorizon"}>
                        <b className="bench-big num">{pct(best.games[i]!.win_probability)}</b>
                      </Src>{" "}
                      to win
                    </span>
                    <span className="win-bar" aria-hidden="true">
                      <span style={{ width: pct(best.games[i]!.win_probability) }} />
                      <span />
                    </span>
                    <span className="dim">
                      <Src k="horizon">If nobody plays more than</Src>
                    </span>
                    <span className="hz-limits">
                      {chances.map((c) => (
                        <span key={c.effort} className={c.effort === best.games[i]!.effort ? "on" : undefined}>
                          <small>{EFFORT_MINUTES[c.effort]} min</small>
                          <b className="num">{pct(c.chance)}</b>
                          {c.effort === best.games[i]!.effort && <small>advised</small>}
                        </span>
                      ))}
                    </span>
                    {g.back_to_back && (
                      <span>
                        <span className="badge warn">2nd night in a row</span>
                      </span>
                    )}
                    {resting.length > 0 && (
                      <span style={{ fontSize: 13 }}>
                        <Term k="loadManaged">Takes the night off</Term>: {nameList(resting)}
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
            <div className="hz-reading">
              {use && <p>{use}</p>}
              {!use && <p className="faint" style={{ fontSize: 13 }}>No extra limit tonight: every plan already stops at this one.</p>}
              <p className="faint help" style={{ fontSize: 13 }}>
                {use && "The button opens Rotation with this limit. "}Every game uses the settings of {planLabel} and the players you have today. A player gets at most {h.budget} minutes over{" "}
                {n === 1 ? "this game" : `these ${n} games`}
                {h.games.some((g) => g.back_to_back) && `, and ${h.back_to_back_budget} over 2 nights in a row`}.
              </p>
            </div>
          </>
        ) : view === "ways" ? (
          <>
            <p className="dim" style={{ fontSize: 13 }}>
              The win chance of each game, with the <Term k="effort">most minutes</Term> of a player
            </p>
            <table className="table fold">
              <thead>
                <tr>
                  <th>Way to share the minutes</th>
                  {h.games.map((g) => (
                    <th key={g.game_id} className="r">
                      <span className="with-media">
                        <TeamLogo id={g.opponent_id} size={18} />
                        {opponent(g.opponent_id).abbr}
                      </span>
                    </th>
                  ))}
                  <th className="r">
                    <Src k="horizon">Wins on average</Src>
                  </th>
                  <th className="r">
                    <Src k="goal">Reach the goal</Src>
                  </th>
                </tr>
              </thead>
              <tbody>
                {h.strategies.map((x, i) => (
                  <tr key={x.name}>
                    <td>
                      {STRATEGY_LABEL[x.name]} {i === 0 && <span className={`badge ${tie ? "info" : "ok"}`}>{tie ? "About the same" : "Recommended"}</span>}
                      <div className="sub">{STRATEGY_NOTE[x.name]}</div>
                    </td>
                    {x.games.map((g, k) => (
                      <td key={g.game_id} className="r num" data-label={opponent(h.games[k]!.opponent_id).abbr}>
                        {pct(g.win_probability)}
                        <div className="sub">{EFFORT_MINUTES[g.effort]} min</div>
                      </td>
                    ))}
                    <td className="r num" data-label="Wins on average">{x.expected_wins.toFixed(1)}</td>
                    <td data-label="Reach the goal" className={`r num${i === 0 && !tie ? " mint" : ""}`}>{pct(x.target_probability)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        ) : (
          <>
            <p className="dim" style={{ fontSize: 13, marginBottom: 6 }}>
              {STRATEGY_LABEL[s.name]}: {STRATEGY_NOTE[s.name]}.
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
                                  <Term k="loadManaged">Sits out some games</Term>: {p.load_managed}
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
    </>
  );
}
