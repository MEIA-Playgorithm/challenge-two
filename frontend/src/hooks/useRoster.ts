import { getGamePlayers, type GamePlayers, type Locks } from "../api";
import { useResource, type Resource } from "./useResource";

// The players of our team for a game, with the ones that the coach added in his plans.
export function useRoster(teamId: string, gameId: string, locks: Locks[]): Resource<GamePlayers> {
  const chosen = [...new Set(locks.flatMap((l) => Object.keys(l).filter((id) => l[id] !== "out")))].sort();
  return useResource(async () => {
    const own = await getGamePlayers(teamId, gameId);
    const joining = chosen.filter((id) => !own.players.some((p) => p.player_id === id));
    return joining.length ? getGamePlayers(teamId, gameId, joining) : own;
  }, [teamId, gameId, chosen.join()]);
}
