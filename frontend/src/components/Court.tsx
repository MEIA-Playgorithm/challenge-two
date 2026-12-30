import { useId } from "react";
import { lastName, POSITION } from "../lib/format";
import { usePlayerImage } from "./Media";

// detail replaces the second line ("Guard · 32 min"). highlight draws an orange ring, for example a player who enters.
export type CourtStarter = { id: string; name: string; slot: string; position: string; minutes: number; detail?: string; highlight?: boolean };

// Half court seen from above, basket at the bottom. G slots up top, F on the wings, C under the basket.
const SPOTS: Record<string, [number, number][]> = {
  G: [
    [118, 92],
    [282, 92],
  ],
  F: [
    [66, 220],
    [334, 220],
  ],
  C: [[200, 256]],
};

export function Court({ starters, label }: { starters: CourtStarter[]; label: string }) {
  const used: Record<string, number> = { G: 0, F: 0, C: 0 };
  return (
    <svg viewBox="0 0 400 380" width="100%" role="img" aria-label={label} className="court-svg">
      <defs>
        <pattern id="boards" width="24" height="380" patternUnits="userSpaceOnUse">
          <rect width="24" height="380" fill="#0b2621" />
          <rect width="1" height="380" fill="#0f2f29" />
        </pattern>
      </defs>
      <rect x="4" y="4" width="392" height="372" rx="14" fill="url(#boards)" stroke="var(--mint)" strokeOpacity="0.55" strokeWidth="2" />
      <g fill="none" stroke="var(--mint)" strokeOpacity="0.5" strokeWidth="2">
        <rect x="140" y="216" width="120" height="160" />
        <circle cx="200" cy="216" r="60" strokeDasharray="6 6" />
        <path d="M30 376 V300 A178 178 0 0 1 370 300 V376" />
        <path d="M150 4 A50 50 0 0 0 250 4" />
        <line x1="180" y1="366" x2="220" y2="366" strokeOpacity="0.8" />
      </g>
      <circle cx="200" cy="356" r="8" fill="none" stroke="var(--ball)" strokeWidth="2.5" />
      {starters.map((s) => {
        const idx = used[s.slot] ?? 0;
        used[s.slot] = idx + 1;
        const [x, y] = SPOTS[s.slot]?.[idx] ?? [200, 200];
        return <Spot key={s.id} starter={s} x={x} y={y} />;
      })}
    </svg>
  );
}

// One starter: his photo in the circle (dashed amber when he plays off position), his name, slot and minutes.
function Spot({ starter: s, x, y }: { starter: CourtStarter; x: number; y: number }) {
  // useId gives characters such as ":" that a url(#...) reference does not accept.
  const clip = `court-${useId().replace(/[^\w-]/g, "")}`;
  const photo = usePlayerImage(s.id);
  const off = !s.position.includes(s.slot);
  return (
    <g transform={`translate(${x} ${y})`}>
      <clipPath id={clip}>
        <circle r="30" />
      </clipPath>
      <circle r="31" fill="var(--floor)" />
      <image href={photo.src} onError={photo.onError} x="-44" y="-33" width="88" height="64" clipPath={`url(#${clip})`} preserveAspectRatio="xMidYMax meet" />
      <circle r="31" fill="none" stroke={s.highlight ? "var(--ball)" : off ? "var(--amber)" : "var(--mint)"} strokeWidth="3" strokeDasharray={off && !s.highlight ? "5 3" : undefined} />
      <text textAnchor="middle" y="54" fontSize="23" fontWeight="600" fill="var(--chalk)">
        {lastName(s.name)}
      </text>
      {s.detail ? (
        <text textAnchor="middle" y="76" fontSize="21" fill={s.highlight ? "var(--ball)" : "var(--dim)"} fontWeight={s.highlight ? 700 : 400}>
          {s.detail}
        </text>
      ) : (
        <text textAnchor="middle" y="74" fontSize="17" fill={off ? "var(--amber)" : "var(--dim)"} fontWeight={off ? 700 : 400}>
          {off ? `${s.position.split("-")[0]} as ${POSITION[s.slot] ?? s.slot}` : (POSITION[s.slot] ?? s.slot)}
          <tspan fill="var(--dim)" fontWeight={400}>
            {" "}
            · <tspan className="svg-num">{s.minutes}</tspan> min
          </tspan>
        </text>
      )}
    </g>
  );
}
