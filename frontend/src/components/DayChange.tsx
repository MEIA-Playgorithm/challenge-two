import { useState } from "react";
import { day } from "../lib/format";
import { useReplay } from "../state/replay";

// A move to another day of the season waits for a yes, because it changes every page and clears the plan of the coach.
// asked is the number of games played on the day asked for; null is no question.
export function useDayChange() {
  const { played, games } = useReplay();
  const [asked, setAsked] = useState<number | null>(null);
  const ask = (n: number) => setAsked(Math.max(0, Math.min(games.length, n)));
  return { asked: asked === played ? null : asked, ask, cancel: () => setAsked(null) };
}

// True when the coach changed the plan of the next game himself, so there is work to lose.
export function useOwnPlan() {
  const { gamePlan } = useReplay();
  return gamePlan?.tried.some((t) => t.own) ?? false;
}

type Props = { asked: number; cancel: () => void; onDone?: () => void };

export function DayButtons({ asked, cancel, onDone }: Props) {
  const { setPlayed } = useReplay();
  return (
    <>
      <button
        className="btn small primary"
        onClick={() => {
          setPlayed(asked);
          cancel();
          onDone?.();
        }}
      >
        Go to this day
      </button>
      <button className="btn small" onClick={cancel}>
        Stay here
      </button>
    </>
  );
}

// The question in 1 line, for a page that does not say which day it is.
export function DayChange({ asked, ...rest }: Omit<Props, "asked"> & { asked: number | null }) {
  const { games, played, opponent } = useReplay();
  const own = useOwnPlan();
  if (asked === null) return null;
  const next = games[asked];
  return (
    <div className="office-ask" role="status">
      <p>
        <b>{asked < played ? "Go back" : "Go forward"}?</b>{" "}
        {next ? (
          <>
            Your next game becomes {day(next.date)} {next.home ? "against" : "at"} the {opponent(next.opponent_id).name}, with {asked} of {games.length} games played.
          </>
        ) : (
          <>All {games.length} games are played, so there is no next game to plan.</>
        )}{" "}
        {own && <span className="office-warn">The game plan you changed will be cleared.</span>}
      </p>
      <DayButtons asked={asked} {...rest} />
    </div>
  );
}
