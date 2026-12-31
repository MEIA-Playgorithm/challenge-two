import { useRef } from "react";
import type { ClosingPlan, PastQuarter } from "../api";
import { useSize } from "../hooks/useSize";

const PAD = { left: 40, right: 8, top: 6, bottom: 36 };

// The smallest lead (side 1) or deficit (side -1) from which real coaches have under half of their usual starters on court.
function coachLimit(plan: ClosingPlan, step: number, side: 1 | -1): number | null {
  const { coach, usual_starters } = plan.moments[step]!;
  let limit: number | null = null;
  for (let size = plan.leads[plan.leads.length - 1]!; size > 0; size--) {
    if (coach[plan.leads.indexOf(side * size)]! >= usual_starters / 2) break;
    limit = size;
  }
  return limit;
}

// The last quarter as a map: the time goes to the right and the lead goes up. The starters rest in the coloured zones.
// The number at the edge of a zone is the smallest lead or deficit to rest from. The dashed line shows where real coaches rest them. A click picks a moment.
// past draws the real lead of a game already played.
export function ClosingMap({ plan, step, lead, us, past, onPick }: { plan: ClosingPlan; step: number; lead: number; us: string; past?: PastQuarter; onPick: (step: number, lead: number) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const { width: W, height: H } = useSize(box, 560, 380);
  const most = plan.leads[plan.leads.length - 1]!;
  const column = (W - PAD.left - PAD.right) / plan.moments.length;
  const row = (H - PAD.top - PAD.bottom) / (2 * most + 1);
  const x = (i: number) => PAD.left + i * column;
  const y = (points: number) => PAD.top + (most + 0.5 - points) * row; // the middle of the row of a lead
  const limitText = plan.moments.map((m) => `${m.minutes_left} minutes left: ahead by ${m.limits.ahead ?? "no lead"}, behind by ${m.limits.behind ?? "no deficit"}`).join("; ");
  const pick = (e: React.MouseEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const i = Math.floor((e.clientX - r.left - PAD.left) / column);
    const points = Math.round(most + 0.5 - (e.clientY - r.top - PAD.top) / row);
    onPick(Math.max(0, Math.min(plan.moments.length - 1, i)), Math.max(-most, Math.min(most, points)));
  };
  return (
    <div ref={box} className="closing-map">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`When the starters can rest. ${limitText}.`} onClick={pick} style={{ cursor: "pointer" }}>
        <rect x={PAD.left} y={PAD.top} width={W - PAD.left - PAD.right} height={H - PAD.top - PAD.bottom} fill="var(--floor-sunk)" />
        {[30, 20, 10, 0, -10, -20, -30].map((points) => (
          <g key={points}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(points)} y2={y(points)} stroke={points ? "var(--line)" : "var(--line-strong)"} />
            <text x={PAD.left - 6} y={y(points) + 4} fontSize="12" fill="var(--dim)" textAnchor="end">
              {points > 0 ? `+${points}` : points}
            </text>
          </g>
        ))}
        {plan.moments.map((m, i) => (
          <g key={m.minutes_left}>
            {m.limits.ahead !== null && <rect x={x(i)} y={PAD.top} width={column} height={y(m.limits.ahead) + row / 2 - PAD.top} fill="var(--us)" opacity={0.42} />}
            {m.limits.behind !== null && (
              <rect x={x(i)} y={y(-m.limits.behind) - row / 2} width={column} height={H - PAD.bottom - y(-m.limits.behind) + row / 2} fill="var(--them)" opacity={0.42} />
            )}
            {m.limits.ahead !== null && (
              <text x={x(i) + column / 2} y={y(m.limits.ahead) + row / 2 + 17} fontSize="15" fontWeight="700" paintOrder="stroke" stroke="var(--floor-sunk)" strokeWidth="5" fill="var(--us-text)" textAnchor="middle">
                +{m.limits.ahead}
              </text>
            )}
            {m.limits.behind !== null && (
              <text x={x(i) + column / 2} y={y(-m.limits.behind) - row / 2 - 7} fontSize="15" fontWeight="700" paintOrder="stroke" stroke="var(--floor-sunk)" strokeWidth="5" fill="var(--them-text)" textAnchor="middle">
                -{m.limits.behind}
              </text>
            )}
            {([1, -1] as const).map((side) => {
              const limit = coachLimit(plan, i, side);
              if (limit === null || limit > most - 3) return null; // at the edge of the map there are few real games
              const level = y(side * limit) + (side * row) / 2;
              return <line key={side} x1={x(i) + 2} x2={x(i + 1) - 2} y1={level} y2={level} stroke="var(--amber)" strokeWidth="2" strokeDasharray="6 4" />;
            })}
            <text x={x(i) + column / 2} y={H - PAD.bottom + 15} fontSize="13" fontWeight={i === step && !past ? 700 : 400} fill={i === step && !past ? "var(--chalk)" : "var(--dim)"} textAnchor="middle">
              {m.minutes_left}
            </text>
          </g>
        ))}
        <text x={x(0) + 8} y={PAD.top + 16} fontSize="15" fontWeight="600" fill="var(--chalk)">
          Rest: {us} far ahead
        </text>
        <text x={x(0) + 8} y={y(0) - 8} fontSize="17" fontWeight="600" fill="var(--chalk)">
          Keep the starters in
        </text>
        <text x={x(0) + 8} y={H - PAD.bottom - 8} fontSize="15" fontWeight="600" fill="var(--chalk)">
          Rest: {us} far behind
        </text>
        <text x={(PAD.left + W - PAD.right) / 2} y={H - 4} fontSize="12" fill="var(--dim)" textAnchor="middle">
          Minutes left in the game
        </text>
        {past ? (
          <>
            <polyline points={past.leads.map((l, i) => `${x(i)},${y(Math.max(-most, Math.min(most, l)))}`).join(" ")} fill="none" stroke="var(--chalk)" strokeWidth="2.5" strokeLinejoin="round" />
            {past.rest_step !== null && (
              <circle cx={x(past.rest_step)} cy={y(Math.max(-most, Math.min(most, past.leads[past.rest_step]!)))} r="8" fill="var(--red)" stroke="var(--floor)" strokeWidth="3" />
            )}
          </>
        ) : (
          <circle cx={x(step) + column / 2} cy={y(lead)} r="8" fill="var(--chalk)" stroke="var(--floor)" strokeWidth="3" />
        )}
      </svg>
    </div>
  );
}
