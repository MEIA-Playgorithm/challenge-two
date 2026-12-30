import { postAbsences, type GamePlayers, type Lock, type Locks, type PlanRequest } from "../api";
import { Await, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { lastName, pct } from "../lib/format";
import { useReplay } from "../state/replay";

type Props = { gameId: string; request: PlanRequest; locks: Locks; setLock: (id: string, lock: Lock | "free") => void; roster: GamePlayers };

// Plan B: the game planned again without each key player, from the player whom the team misses most.
export function PlanB({ gameId, request, locks, setLock, roster }: Props) {
  const { team } = useReplay();
  const plans = useResource(() => postAbsences(team.id, gameId, request), [team.id, gameId, JSON.stringify(request)]);
  const name = (id: string) => lastName(roster.players.find((p) => p.player_id === id)?.name ?? id);
  return (
    <Await r={plans} what="the plans without each player" slowNote="The planner plans the game again for each player.">
      {(b) =>
        b.win_chance === null ? (
          <p className="dim">No plan, so there is no plan B.</p>
        ) : (
          <>
            <p className="faint" style={{ fontSize: 12, marginBottom: 6 }}>
              With this plan: <Src k="winPlan">{pct(b.win_chance, 1)}</Src> to win. Without each player (the real loss is probably larger):
            </p>
            <div className="scroll" tabIndex={0} role="region" aria-label="Plan without each player">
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
                      <button className="btn small" aria-pressed={out} aria-label={out ? `Bring ${name(p.player_id)} back` : `Lock ${name(p.player_id)} out`} onClick={() => setLock(p.player_id, out ? "free" : "out")}>
                        {out ? "Undo" : "Out"}
                      </button>
                      <span className="sub">
                        {p.gains.map((g) => `${name(g.player_id)} +${g.minutes}`).join(", ")}
                        {p.new_starters.length > 0 && `. ${p.new_starters.map(name).join(" and ")} start${p.new_starters.length === 1 ? "s" : ""}`}
                      </span>
                    </li>
                  );
                })}
              </ul>
            </div>
          </>
        )
      }
    </Await>
  );
}

// A loss of win chance in points. Under 0.05 points there is no loss to show.
const points = (cost: number) => (cost * 100 < 0.05 ? "no loss" : `-${(cost * 100).toFixed(1)}`);
