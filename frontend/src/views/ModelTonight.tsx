import { getGameRead, postSubstitutions } from "../api";
import { Bones } from "../components/Bones";
import { Await, Empty } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { useReplay } from "../state/replay";
import { PlanProof } from "./PlanWhy";

// The proof of the plan in use for the next game. Page: Trust (Decisions, Tonight's plan).
export function ModelTonight() {
  const { team, nextGame } = useReplay();
  if (!nextGame) return <Empty title="No game left">Choose an earlier day to see the plan of a game.</Empty>;
  return <Tonight key={`${team.id} ${nextGame.game_id}`} gameId={nextGame.game_id} opponentId={nextGame.opponent_id} />;
}

function Tonight({ gameId, opponentId }: { gameId: string; opponentId: string }) {
  const { team, gamePlan, opponent } = useReplay();
  const read = useResource(() => getGameRead(team.id, gameId), [team.id, gameId]);
  const score = (gamePlan?.gameId === gameId ? gamePlan.tried[gamePlan.current]?.score : undefined) ?? read.data?.options[0]?.score;
  const key = score ? JSON.stringify(score.request) : "";
  const subs = useResource(() => (score?.result.plan ? postSubstitutions(team.id, gameId, score.request) : Promise.resolve(null)), [team.id, gameId, key]);
  return (
    <section className="board fill" aria-labelledby="tonight-h">
      <header>
        <h2 id="tonight-h">Your plan against {opponent(opponentId).name}</h2>
      </header>
      <Await r={read} what="the plan of the next game" frame={<Bones n={8} />}>
        {() => score && (
          <div className="scroll" tabIndex={0} role="region" aria-label="The proof of the plan">
            <PlanProof gameId={gameId} request={score.request} result={score.result} solve={subs.data} />
          </div>
        )}
      </Await>
    </section>
  );
}
