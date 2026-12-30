import type { ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import { postRest, type PlanRequest, type RestChoice, type RestPlan } from "../api";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { Await, Segmented, Src, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, lastName, pct } from "../lib/format";
import { useReplay } from "../state/replay";

const GAMES = 5;
const GOAL = 3;
const MOST_RESTING = 4; // the backend compares the nights of at most 4 players
const TIE = 0.01; // under 1 point of goal chance, the nights are a tie

type Props = { gameId: string; request: PlanRequest; planLabel: string; onRestTonight: (ids: string[]) => void; choice: ReactNode };

// Which night should he rest? The cost of each night without each key player, and the best nights together.
export function PlanRest({ gameId, request, planLabel, onRestTonight, choice }: Props) {
  const { team, games, played } = useReplay();
  const left = Math.max(1, Math.min(GAMES, games.length - played));
  // The goal and the players live in the address, so they survive a move to another tab.
  const [params, setParams] = useSearchParams();
  const target = Math.max(1, Math.min(Number(params.get("restgoal")) || GOAL, left));
  const resting = (params.get("rest") ?? "").split(",").filter(Boolean);
  const set = (key: string, value: string) =>
    setParams(
      (p) => {
        if (value) p.set(key, value);
        else p.delete(key);
        return p;
      },
      { replace: true },
    );
  // A player who is locked out tonight is not in the table, so he cannot get a night.
  const asked = resting.filter((id) => request.locks[id] !== "out");
  const req = { games: GAMES, target, resting: asked, locks: request.locks, profile: request.profile, max_rotation: request.max_rotation };
  const plan = useResource(() => postRest(team.id, gameId, req), [team.id, gameId, JSON.stringify(req)]);
  const toggle = (id: string) => set("rest", (asked.includes(id) ? asked.filter((x) => x !== id) : [...asked, id]).join(","));
  return (
    <Await r={plan} what="the rest nights" slowNote="The planner plans each game again without each key player.">
      {(r) => (
        <div className="hub-horizon">
          <section className="board" aria-labelledby="rest-h">
            <header>
              <h2 id="rest-h">
                Which <Term k="restNight">night</Term> can he rest?
              </h2>
              <div className="right">
                <Segmented
                  small
                  label="Win goal"
                  value={String(target)}
                  onChange={(v) => set("restgoal", v)}
                  options={r.games.map((_, i) => ({ value: String(i + 1), label: `Win ${i + 1}+` }))}
                />
              </div>
            </header>
            <div className="hz-bar">
              {choice}
              <span className="faint" style={{ fontSize: 13 }}>
                Points of win chance lost when he misses the game. Tick who needs a night.
              </span>
            </div>
            <RestTable r={r} asked={asked} toggle={toggle} />
            <Answer r={r} busy={plan.status === "loading"} onRestTonight={onRestTonight} />
            <p className="faint" style={{ fontSize: 12 }}>
              The real cost is probably higher: without their best player, teams lost 4.7 points of margin in 2025-26, and the model expects 0.9. Every game uses the priorities and the rotation size of {planLabel}. Later games use the same players and forecasts as tonight.
            </p>
          </section>
        </div>
      )}
    </Await>
  );
}

function RestTable({ r, asked, toggle }: { r: RestPlan; asked: string[]; toggle: (id: string) => void }) {
  const { opponent } = useReplay();
  const best = r.choices.find((c) => c.name === "best");
  return (
    <div className="scroll" tabIndex={0} role="region" aria-label="Cost of each rest night">
      <table className="table fold rest-table">
        <thead>
          <tr>
            <th>Needs a night</th>
            {r.games.map((g, i) => (
              <th key={g.game_id} className="r">
                <span className="with-media">
                  {g.home ? "vs" : "at"} <TeamLogo id={g.opponent_id} size={18} /> {opponent(g.opponent_id).abbr}
                </span>
                <div className="sub">{i === 0 ? "Tonight" : day(g.date)}</div>
                <div className="sub">
                  <Src k={i === 0 ? "winPlan" : "winHorizon"} extra="With nobody resting.">
                    {pct(g.win_chance)} to win
                  </Src>
                </div>
                {g.back_to_back && <span className="badge warn">Back-to-back</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {r.players.map((p) => {
            const on = asked.includes(p.player_id);
            return (
              <tr key={p.player_id}>
                <td>
                  <label className="player-cell">
                    <input type="checkbox" checked={on} disabled={!on && asked.length >= MOST_RESTING} onChange={() => toggle(p.player_id)} />
                    <PlayerAvatar id={p.player_id} size={28} />
                    <span className="name">{lastName(p.name)}</span>
                  </label>
                </td>
                {p.costs.map((cost, i) => {
                  const g = r.games[i]!;
                  const chosen = best?.nights[p.player_id] === g.game_id;
                  return (
                    <td key={g.game_id} className={`r num${chosen ? " rest-night" : ""}`} data-label={opponent(g.opponent_id).abbr}>
                      <Src k="rest">{cost === null ? "cannot rest" : cost * 100 < 0.05 ? "none" : (cost * 100).toFixed(1)}</Src>
                      {chosen && <div className="sub">Rest</div>}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Answer({ r, busy, onRestTonight }: { r: RestPlan; busy: boolean; onRestTonight: (ids: string[]) => void }) {
  const { opponent } = useReplay();
  const find = (name: RestChoice["name"]) => r.choices.find((c) => c.name === name);
  const best = find("best");
  const worst = find("worst");
  const habit = find("back_to_back");
  if (busy) return <p className="hz-reading dim" role="status">Planning the nights</p>;
  if (!best || !worst) return <p className="hz-reading dim">{r.compared === 0 && "Tick 1 to 4 players to see their best nights together."}</p>;
  const name = (id: string) => lastName(r.players.find((p) => p.player_id === id)?.name ?? id);
  const tonight = Object.keys(best.nights).filter((id) => best.nights[id] === r.games[0]!.game_id);
  const lost = (a: RestChoice, b: RestChoice) => ((a.target_probability - b.target_probability) * 100).toFixed(1);
  const tie = best.target_probability - worst.target_probability < TIE;
  return (
    <div className="hz-reading" role="status">
      <p>
        <b>Best nights:</b>{" "}
        {r.games
          .map((g, i) => ({ g, i, ids: Object.keys(best.nights).filter((id) => best.nights[id] === g.game_id) }))
          .filter((x) => x.ids.length)
          .map(({ g, i, ids }) => `${ids.map(name).join(" and ")} ${i === 0 ? "tonight" : day(g.date)} (${opponent(g.opponent_id).abbr})`)
          .join(", ")}
        . The chance to win {r.target} or more is{" "}
        <Src k="restBest" extra={`${r.compared} choices compared.`}>
          <b className="mint">{pct(best.target_probability, 1)}</b>
        </Src>
        , against {pct(r.nobody.target_probability, 1)} when nobody rests and {pct(worst.target_probability, 1)} on the worst nights.
      </p>
      <p>
        {tie ? "The nights are close to a tie, so choose them for the bodies of the players." : `The right nights save ${lost(best, worst)} points against the worst ones.`}
        {habit && ` Resting on the back-to-back costs ${lost(best, habit)} points more than the best nights.`}
      </p>
      {tonight.length > 0 && (
        <p>
          <button className="btn small" onClick={() => onRestTonight(tonight)}>
            Take {tonight.map(name).join(" and ")} out tonight
          </button>
        </p>
      )}
    </div>
  );
}
