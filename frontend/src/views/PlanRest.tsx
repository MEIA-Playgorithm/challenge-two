import { useSearchParams } from "react-router-dom";
import { postRest, type PlanRequest, type RestChoice, type RestPlan } from "../api";
import { REST_GAMES, REST_GOAL, restRequest } from "../lib/requests";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { Bones } from "../components/Bones";
import { Await, Segmented, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, lastName, nameList, pct, shortNames } from "../lib/format";
import { useReplay } from "../state/replay";

const GAMES = REST_GAMES;
const GOAL = REST_GOAL;
const MOST_RESTING = 4; // the backend compares the nights of at most 4 players
const TIE = 0.01; // under 1 point of win chance, the nights are about the same

type Props = { gameId: string; request: PlanRequest; planLabel: string; onRestTonight: (ids: string[]) => void };

// Who can rest, on which night, and what it costs: the win chance of each night without each key player, and the best nights together.
export function PlanRest({ gameId, request, planLabel, onRestTonight }: Props) {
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
  const req = restRequest(request, target, asked);
  const plan = useResource(() => postRest(team.id, gameId, req), [team.id, gameId, JSON.stringify(req)]);
  const toggle = (id: string) => set("rest", (asked.includes(id) ? asked.filter((x) => x !== id) : [...asked, id]).join(","));
  return (
    <Await r={plan} what="the rest nights" slowNote="The app plans each game again without each key player." frame={<Bones n={8} />}>
      {(r) => (
        <>
              {r.games.length > 1 && (
                <span className="bench-goal">
                  <span className="dim">Goal: win at least</span>
                  <Segmented
                    small
                    label="Games to win, at least"
                    value={String(target)}
                    onChange={(v) => set("restgoal", v)}
                    options={r.games.map((_, i) => ({ value: String(i + 1), label: String(i + 1) }))}
                  />
                  <span className="dim">of {r.games.length}</span>
                </span>
              )}
            <Answer r={r} asked={asked} busy={plan.status === "loading"} onRestTonight={onRestTonight} />
            <RestTable r={r} asked={asked} toggle={toggle} />
            <p className="faint bench-note no-help">The real cost of a missing star can be higher.</p>
            <p className="faint bench-note help">
              The app counts about 2 points of score for a missing best player. Teams really lost about 4 to 5, so the real cost can be higher. Every game uses the settings of {planLabel} and the players you have
              today.
            </p>
        </>
      )}
    </Await>
  );
}

// "about 4 points" or "6 to 7 points": what a missed game costs in win chance, over the nights.
function costText(costs: (number | null)[]): string {
  const known = costs.filter((c) => c !== null).map((c) => Math.round(c * 100));
  if (!known.length) return "cannot rest";
  const low = Math.max(0, Math.min(...known));
  const high = Math.max(0, ...known);
  if (high < 1) return Math.max(...known) < 0 ? "no cost" : "under 1 point";
  return low === high ? `about ${high} ${high === 1 ? "point" : "points"}` : `${low} to ${high} points`;
}

function RestTable({ r, asked, toggle }: { r: RestPlan; asked: string[]; toggle: (id: string) => void }) {
  const { opponent } = useReplay();
  const best = r.choices.find((c) => c.name === "best");
  const short = shortNames(r.players);
  return (
    <div className="scroll" tabIndex={0} role="region" aria-label="Win chance of each game without each player">
      <table className="table fold rest-table">
        <thead>
          <tr>
            <th>Player</th>
            {r.games.map((g, i) => (
              <th key={g.game_id} className="r">
                <span className="with-media">
                  {g.home ? "vs" : "at"} <TeamLogo id={g.opponent_id} size={18} /> {opponent(g.opponent_id).abbr}
                </span>
                <div className="sub">{i === 0 ? "Tonight" : day(g.date)}</div>
                {g.back_to_back && <span className="badge warn">2nd night in a row</span>}
              </th>
            ))}
            <th className="r">
              A night off costs
              <div className="sub">of win chance</div>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr className="rest-all">
            <td>
              <b>Win chance if everybody plays</b>
            </td>
            {r.games.map((g, i) => (
              <td key={g.game_id} className="r num" data-label={opponent(g.opponent_id).abbr}>
                <Src k={i === 0 ? "winPlan" : "winHorizon"}>
                  <b>{pct(g.win_chance)}</b>
                </Src>
              </td>
            ))}
            <td className="bench-empty" />
          </tr>
          {r.players.map((p) => {
            const on = asked.includes(p.player_id);
            return (
              <tr key={p.player_id}>
                <td>
                  <label className="player-cell">
                    <input type="checkbox" checked={on} disabled={!on && asked.length >= MOST_RESTING} onChange={() => toggle(p.player_id)} />
                    <PlayerAvatar id={p.player_id} size={26} />
                    <span>
                      <span className="dim">Without</span> <span className="name">{short.get(p.player_id)}</span>
                    </span>
                  </label>
                </td>
                {p.costs.map((cost, i) => {
                  const g = r.games[i]!;
                  const chosen = best?.nights[p.player_id] === g.game_id;
                  return (
                    <td key={g.game_id} className={`r num${chosen ? " rest-night" : ""}`} data-label={opponent(g.opponent_id).abbr}>
                      {chosen && <b className="mint">Rest </b>}
                      <Src k="rest" cell>
                        {cost === null ? "cannot rest" : pct(g.win_chance - cost)}
                      </Src>
                    </td>
                  );
                })}
                <td className="r num" data-label="Costs">
                  <Src k="rest" cell>
                    {costText(p.costs)}
                  </Src>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Answer({ r, asked, busy, onRestTonight }: { r: RestPlan; asked: string[]; busy: boolean; onRestTonight: (ids: string[]) => void }) {
  const { opponent } = useReplay();
  const find = (name: RestChoice["name"]) => r.choices.find((c) => c.name === name);
  const best = find("best");
  const worst = find("worst");
  const habit = find("back_to_back");
  const name = (id: string) => lastName(r.players.find((p) => p.player_id === id)?.name ?? id);
  const when = (i: number) => `${i === 0 ? "tonight" : `on ${day(r.games[i]!.date)}`} ${r.games[i]!.home ? "vs" : "at"} ${opponent(r.games[i]!.opponent_id).city}`;
  if (busy)
    return (
      <div className="bench-answer" role="status">
        <p className="bench-big">Looking for the best nights</p>
      </div>
    );
  if (!best || !worst) {
    const same = r.players.every((p) => {
      const known = p.costs.filter((c) => c !== null);
      return known.length > 0 && Math.max(...known) - Math.min(...known) < TIE;
    });
    return (
      <div className="bench-answer" role="status">
        <p className="bench-big">{asked.length ? "No night works for these players" : r.games.length > 1 && same ? "Rest a player on any night: the cost is about the same" : "Who needs a night off?"}</p>
        <p>
          {asked.length
            ? "Untick a player: the others cannot fill the game."
            : `${r.games.length > 1 && same ? "Choose who rests, not which night. " : ""}Tick 1 to ${MOST_RESTING} players in the table${r.games.length > 1 ? ", and the app picks a night for each" : " to see what it costs"}.`}
        </p>
      </div>
    );
  }
  const nights = r.games.map((g, i) => ({ i, ids: Object.keys(best.nights).filter((id) => best.nights[id] === g.game_id) })).filter((x) => x.ids.length);
  const tonight = nights.find((x) => x.i === 0)?.ids ?? [];
  const tie = best.target_probability - worst.target_probability < TIE;
  const points = (a: RestChoice, b: RestChoice) => ((a.target_probability - b.target_probability) * 100).toFixed(1);
  const lost = Math.round(r.nobody.target_probability * 100) - Math.round(best.target_probability * 100);
  // On a tie the coach may as well rest them tonight, inside the most players of 1 night.
  const instead = tie && !tonight.length && asked.length <= r.most_on_a_night && asked.every((id) => typeof r.players.find((p) => p.player_id === id)?.costs[0] === "number");
  return (
    <div className="bench-answer" role="status">
      <p className="bench-big">Rest {nights.map(({ i, ids }) => `${nameList(ids.map(name))} ${when(i)}`).join("; ")}</p>
      <p>
        Your chance to win {r.games.length === 1 ? "tonight" : r.target === r.games.length ? (r.target === 2 ? "both games" : `all ${r.target} games`) : `at least ${r.target} of the next ${r.games.length}`} is{" "}
        <Src k="restBest" extra={`${r.compared} choices compared.`}>
          <b>{pct(best.target_probability)}</b>
        </Src>
        {lost > 0 ? `, ${lost} ${lost === 1 ? "point" : "points"} less than if nobody rests.` : ", about the same as if nobody rests."}{" "}
        {tie ? (
          <>
            <b>The other nights are about as good</b>, so pick the ones that suit the players.
          </>
        ) : (
          `The worst nights cost ${points(best, worst)} points more.`
        )}
        {habit && best.target_probability - habit.target_probability >= TIE && ` Resting on the second night in a row costs ${points(best, habit)} points more.`}
      </p>
      {(tonight.length > 0 || instead) && (
        <p>
          <button className={`btn small${tonight.length ? " primary" : ""}`} onClick={() => onRestTonight(tonight.length ? tonight : asked)}>
            {tonight.length ? `Take ${nameList(tonight.map(name))} out tonight` : `Rest ${nameList(asked.map(name))} tonight instead`}
          </button>
        </p>
      )}
    </div>
  );
}
