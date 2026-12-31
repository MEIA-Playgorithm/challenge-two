import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { TeamLogo } from "../components/Media";
import { teamColor } from "../lib/teams";
import { useReplay } from "./replay";

// The switch of team: its colour floods the screen from the logo that the coach pressed, the app changes behind it,
// and the colour fades. It never waits for data: each page shows its own loading.
const COVER = 190; // milliseconds until the colour covers the screen
const HOLD = 260; // the name of the team stays this long
const FADE = 220;

type Stage = "cover" | "hold" | "out";
type Show = { id: string; x: number; y: number; quick: boolean; stage: Stage };
type Go = (id: string, from: Element | null, quick?: boolean) => void;

const EntranceContext = createContext<{ go: Go; covered: boolean }>({ go: () => {}, covered: false });
export const useTeamSwitch = () => useContext(EntranceContext);

export function EntranceProvider({ children }: { children: ReactNode }) {
  const { team, teams, setTeam } = useReplay();
  const [show, setShow] = useState<Show | null>(null);
  const [said, setSaid] = useState("");
  const timers = useRef<number[]>([]);
  const setTeamRef = useRef(setTeam);
  setTeamRef.current = setTeam; // the switch happens later, with the plan and the day of that moment
  const stop = () => timers.current.forEach((t) => window.clearTimeout(t));
  useEffect(() => stop, []);

  const go = useCallback<Go>(
    (id, from, quick = false) => {
      stop();
      if (id === team.id) return setShow(null);
      const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      const box = from?.getBoundingClientRect();
      const base = { id, x: box ? box.x + box.width / 2 : window.innerWidth / 2, y: box ? box.y + box.height / 2 : window.innerHeight, quick: quick || calm };
      const cover = calm ? 60 : COVER;
      const hold = quick || calm ? 40 : HOLD;
      setShow({ ...base, stage: "cover" });
      const at = (ms: number, f: () => void) => window.setTimeout(f, ms);
      timers.current = [
        at(cover, () => {
          setTeamRef.current(id);
          setShow({ ...base, stage: "hold" });
          setSaid(`Now coaching the ${teams[id]?.city ?? ""} ${teams[id]?.name ?? ""}`);
        }),
        at(cover + hold, () => setShow({ ...base, stage: "out" })),
        at(cover + hold + FADE, () => setShow(null)),
      ];
    },
    [team.id, teams],
  );
  const covered = show !== null && show.stage !== "out";
  const value = useMemo(() => ({ go, covered }), [go, covered]);
  return (
    <EntranceContext.Provider value={value}>
      <p className="sr-only" role="status">
        {said}
      </p>
      {children}
      {show && (
        <div className={`entrance ${show.stage}${show.quick ? " quick" : ""}`} style={{ "--team": teamColor(show.id), "--ox": `${show.x}px`, "--oy": `${show.y}px` } as CSSProperties} aria-hidden="true">
          {!show.quick && (
            <div key={show.id} className="entrance-name">
              <TeamLogo id={show.id} size={220} />
              <p>
                <small>{teams[show.id]?.city}</small>
                {teams[show.id]?.name}
              </p>
            </div>
          )}
        </div>
      )}
    </EntranceContext.Provider>
  );
}
