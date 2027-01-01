import { postAbsences, type GamePlayers, type Lock, type Locks, type PlanRequest } from "../api";
import { Await, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { lastName, pct } from "../lib/format";
import { useReplay } from "../state/replay";

type Props = { gameId: string; request: PlanRequest; locks: Locks; setLock: (id: string, lock: Lock | "free") => void; roster: GamePlayers };

// The backup plans: the game planned again without each key player, from the player whom the team misses most.
export function PlanB({ gameId, request, locks, setLock, roster }: Props) {
  const { team } = useReplay();
  const plans = useResource(() => postAbsences(team.id, gameId, request), [team.id, gameId, JSON.stringify(request)]);
  const name = (id: string) => lastName(roster.players.find((p) => p.player_id === id)?.name ?? id);
  return (
    <Await r={plans} what="the plans without each player" slowNote="The app plans the game again without each player.">
      {(b) =>
        b.win_chance === null ? (
          <p className="dim">No plan, so there is no backup plan.</p>
        ) : (
          <>
            <p className="dim plan-small">
              Your win chance if he cannot play. Now: <Src k="winPlan">{pct(b.win_chance, 1)}</Src>.
            </p>
            <div className="scroll" tabIndex={0} role="region" aria-label="The plan without each player">
              <ul className="planb">
                {b.plans.map((p) => {
                  const out = locks[p.player_id] === "out";
                  return (
                    <li key={p.player_id}>
                      <b>{name(p.player_id)}</b>
                      <span className="num">
                        {p.win_chance === null || p.cost === null ? (
                          "no plan"
                        ) : (
                          <Src k="rest">
                            <b>{pct(p.win_chance, 1)}</b> ({points(p.cost)})
                          </Src>
                        )}
                      </span>
                      <button className="btn small" aria-pressed={out} aria-label={out ? `Bring ${name(p.player_id)} back` : `Set ${name(p.player_id)} to Out`} onClick={() => setLock(p.player_id, out ? "free" : "out")}>
                        {out ? "Undo" : "Set Out"}
                      </button>
                      <span className="sub">
                        {p.new_starters.length > 0 && `${p.new_starters.map(name).join(" and ")} start${p.new_starters.length === 1 ? "s" : ""}. `}
                        {p.cost !== null && p.cost * 100 < 0.05 && "The app cannot see his defence. "}
                        {p.gains.length > 0 && `More minutes: ${p.gains.map((g) => `${name(g.player_id)} +${g.minutes}`).join(", ")}`}
                      </span>
                    </li>
                  );
                })}
              </ul>
            </div>
            <p className="faint plan-small plan-limit">The app counts about 2 points of score for a missing best player. Teams really lost about 4 to 5, so the real cost can be higher.</p>
          </>
        )
      }
    </Await>
  );
}

// A loss of win chance in points. Under 0.05 points there is no loss to show.
const points = (cost: number) => (cost * 100 < 0.05 ? "no clear loss" : `-${(cost * 100).toFixed(1)}`);
