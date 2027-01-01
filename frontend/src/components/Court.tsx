import { useId } from "react";
import { lastName, POSITION } from "../lib/format";
import { HalfCourtLines, HalfCourtPaint } from "./CourtLines";
import { usePlayerImage } from "./Media";

// detail replaces the second line ("Guard · 32 min"). highlight draws a dark name plate, for example a player who enters.
export type CourtStarter = { id: string; name: string; slot: string; position: string; minutes: number; short?: string; detail?: string; highlight?: boolean };

// Half a court seen from above (50 by 47 feet, 8 units for 1 foot), with the basket at the bottom.
// G slots up top, F on the wings, C in the key.
export const SPOTS: Record<string, [number, number][]> = {
  G: [
    [108, 46],
    [292, 46],
  ],
  F: [
    [64, 176],
    [336, 176],
  ],
  C: [[200, 240]],
};

// The floor alone, 400 by 376.
export function Floor() {
  const floor = `floor-${useId().replace(/[^\w-]/g, "")}`;
  return (
    <>
      <clipPath id={floor}>
        <rect width="400" height="376" rx="22" />
      </clipPath>
      <g clipPath={`url(#${floor})`}>
        <rect width="400" height="376" className="court-floor" />
        <g transform="matrix(0 -8 8 0 0 376)">
          <HalfCourtPaint className="court-key" />
          <g className="court-lines">
            <HalfCourtLines />
            <circle cx="47" cy="25" r="6" />
          </g>
        </g>
      </g>
      <rect x="0.75" y="0.75" width="398.5" height="374.5" rx="21" className="court-edge" />
    </>
  );
}

export function Court({ starters, label }: { starters: CourtStarter[]; label: string }) {
  const used: Record<string, number> = { G: 0, F: 0, C: 0 };
  return (
    <svg viewBox="0 0 400 376" width="100%" role="img" aria-label={label} className="court-svg" preserveAspectRatio="xMidYMin meet">
      <Floor />
      {starters.map((s) => {
        const idx = used[s.slot] ?? 0;
        used[s.slot] = idx + 1;
        const [x, y] = SPOTS[s.slot]?.[idx] ?? [200, 200];
        return <Spot key={s.id} starter={s} x={x} y={y} />;
      })}
    </svg>
  );
}

// One starter: his photo, and under it his name, slot and minutes as plain text.
// A light plate is a player who comes in. A dashed ring is a player off his position.
function Spot({ starter: s, x, y }: { starter: CourtStarter; x: number; y: number }) {
  // useId gives characters such as ":" that a url(#...) reference does not accept.
  const clip = `court-${useId().replace(/[^\w-]/g, "")}`;
  const photo = usePlayerImage(s.id);
  const off = !s.position.includes(s.slot);
  const name = s.short ?? lastName(s.name);
  const line = s.detail ?? `${off ? `${s.position.split("-")[0]} as ${POSITION[s.slot] ?? s.slot}` : (POSITION[s.slot] ?? s.slot)}, ${s.minutes} min`;
  const width = Math.max(name.length * 10.6, line.length * 7.2) + 20; // close to the width of the text
  const shift = Math.max(width / 2 + 2 - x, 0) - Math.max(x + width / 2 - 398, 0); // the text stays on the floor
  return (
    <g transform={`translate(${x} ${y})`} className={s.highlight ? "spot enters" : "spot"}>
      <clipPath id={clip}>
        <circle r="38" />
      </clipPath>
      <circle r="38" className="spot-disc" />
      <image href={photo.src} onError={photo.onError} x="-54" y="-39" width="108" height="78" clipPath={`url(#${clip})`} preserveAspectRatio="xMidYMax meet" />
      <circle r="39" className={off ? "spot-ring off" : "spot-ring"} />
      <g transform={`translate(${shift} 0)`} textAnchor="middle">
        {s.highlight && <rect x={-width / 2} y="43" width={width} height="43" rx="12" className="spot-plate" />}
        <text y="61" className="spot-name">{name}</text>
        <text y="79" className="spot-line svg-num">{line}</text>
      </g>
    </g>
  );
}
