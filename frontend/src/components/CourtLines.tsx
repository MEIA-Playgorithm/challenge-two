// The lines of an NBA court, in feet, from the rule book. Every court of the app is drawn from here.

// 1 half: the baseline is at x = 0, the halfway line at x = 47, and y goes from 1 sideline (0) to the other (50).
const RIM = 5.25;
const THREE = 23.75; // the radius of the 3-point line around the rim
const CORNER = 22; // from the rim to the 3-point line in the corner
const BREAK = RIM + Math.sqrt(THREE ** 2 - CORNER ** 2); // where the straight part meets the arc

export function HalfCourtLines() {
  return (
    <>
      <rect x="0" y="17" width="19" height="16" />
      <path d="M19 19a6 6 0 0 1 0 12" />
      <path d="M19 19a6 6 0 0 0 0 12" className="court-dash" />
      <path d={`M0 3H${BREAK}A${THREE} ${THREE} 0 0 1 ${BREAK} 47H0`} />
      <path d="M4 22v6" />
      <circle cx={RIM} cy="25" r="0.75" />
      <path d={`M4 21H${RIM}A4 4 0 0 1 ${RIM} 29H4`} />
    </>
  );
}

// The key of 1 half, for the paint.
export const HalfCourtPaint = ({ className }: { className: string }) => <rect x="0" y="17" width="19" height="16" className={className} />;

const MARGIN = 2; // feet of floor around the lines

// The whole court from above, 94 by 50 feet, with our end on the left. upright turns it, for a narrow card.
export function FullCourt({ upright = false, className }: { upright?: boolean; className: string }) {
  const box = upright ? [50, 94] : [94, 50];
  return (
    <svg className={className} viewBox={`${-MARGIN} ${-MARGIN} ${box[0]! + 2 * MARGIN} ${box[1]! + 2 * MARGIN}`} preserveAspectRatio="xMidYMid meet" aria-hidden="true">
      <g transform={upright ? "matrix(0 1 1 0 0 0)" : undefined}>
        <HalfCourtPaint className="paint-us" />
        <g transform="matrix(-1 0 0 1 94 0)">
          <HalfCourtPaint className="paint-them" />
        </g>
        <rect width="94" height="50" />
        <path d="M47 0v50" />
        <circle cx="47" cy="25" r="6" />
        <circle cx="47" cy="25" r="2" />
        <HalfCourtLines />
        <g transform="matrix(-1 0 0 1 94 0)">
          <HalfCourtLines />
        </g>
      </g>
    </svg>
  );
}
