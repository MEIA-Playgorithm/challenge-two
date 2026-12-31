import { getGameRead, type Locks, type PlanScore } from "../api";
import { planInWords } from "../lib/plans";
import { useReplay } from "../state/replay";
import { planName, RECOMMENDED } from "../views/planText";
import { useResource } from "./useResource";

type PlanInUse = {
  score: PlanScore | null; // null while it loads, or when no plan is possible
  words: string; // "the recommended plan"
  own: boolean;
  loading: boolean;
  locks: Locks;
};

// The plan that counts for a game: the one on the screen of the Game plan, or the recommended one before the coach
// opens it. Home, Predictions and the Game plan read it here, so they show the same win chance.
export function usePlanInUse(gameId: string): PlanInUse {
  const { team, gamePlan } = useReplay();
  const mine = gamePlan?.gameId === gameId ? gamePlan : null;
  const read = useResource(() => getGameRead(team.id, gameId), [team.id, gameId]);
  const plan = mine?.tried[mine.current];
  const score = plan?.score ?? read.data?.options[0]?.score ?? null;
  return {
    score: score?.win_probability == null ? null : score,
    words: planInWords(mine ? planName(mine.tried, mine.current) : RECOMMENDED),
    own: plan?.own ?? false,
    loading: !score && read.status === "loading",
    locks: score?.request.locks ?? {},
  };
}
