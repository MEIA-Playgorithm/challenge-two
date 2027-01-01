import type { Reason } from "../lib/reasons";
import { TeamLogo } from "./Media";
import { Src } from "./ui";

// The reasons of a win chance as bars from the middle. As in the ring, our side is on the left and theirs on the right,
// each in its colour. The logo next to the points names the team that a reason helps, so a red or a green bar never
// reads as bad or good.
export function WhyBars({ reasons, us, them, usId, themId }: { reasons: Reason[]; us: string; them: string; usId: string; themId: string }) {
  const widest = Math.max(1, ...reasons.map((r) => Math.abs(r.points)));
  return (
    <ul className="why">
      {reasons.map((r) => {
        const ours = r.points >= 0;
        return (
          <li key={r.text}>
            <span>{r.text}</span>
            <Src k="win">
              <b className="num with-media">
                {Math.abs(r.points).toFixed(1)} <span className="sr-only">points for {ours ? us : them}</span>
                <TeamLogo id={ours ? usId : themId} size={20} />
              </b>
            </Src>
            <span className={ours ? "why-bar" : "why-bar them"} aria-hidden="true">
              <i style={{ width: `${(Math.abs(r.points) / widest) * 50}%` }} />
            </span>
          </li>
        );
      })}
    </ul>
  );
}
