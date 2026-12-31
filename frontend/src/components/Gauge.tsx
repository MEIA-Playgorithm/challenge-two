import type { SourceKey } from "../lib/sources";
import { pct } from "../lib/format";
import { TeamLogo } from "./Media";
import { Src } from "./ui";

const R = 84;
const LENGTH = Math.PI * R;

// The win chance as half a ring: our part in our colour, theirs in theirs, and our number in the middle.
export function Gauge({ p, us, them, usId, themId, src = "win", size = 300 }: { p: number; us: string; them: string; usId: string; themId: string; src?: SourceKey; size?: number }) {
  return (
    <div className="gauge" style={{ maxWidth: size }}>
      <svg viewBox="0 0 200 112" role="img" aria-label={`${us} ${pct(p)}, ${them} ${100 - parseInt(pct(p))}%`}>
        {/* Each arc stops short of the other by its round end and a small gap. */}
        <path d={`M184 100 A${R} ${R} 0 0 0 16 100`} fill="none" stroke="var(--them)" strokeWidth="16" strokeLinecap="round" strokeDasharray={`${Math.max(0.1, (1 - p) * LENGTH - 10)} 999`} />
        <path d={`M16 100 A${R} ${R} 0 0 1 184 100`} fill="none" stroke="var(--us)" strokeWidth="16" strokeLinecap="round" strokeDasharray={`${Math.max(0.1, p * LENGTH - 10)} 999`} />
      </svg>
      <div className="gauge-mid">
        <Src k={src}>
          <b className="num">{pct(p)}</b>
        </Src>
        <span>to win</span>
      </div>
      <div className="gauge-ends">
        <span className="with-media">
          <TeamLogo id={usId} size={24} /> {us}
        </span>
        <span className="with-media">
          {them} <span className="num them">{100 - parseInt(pct(p))}%</span> <TeamLogo id={themId} size={24} />
        </span>
      </div>
    </div>
  );
}
