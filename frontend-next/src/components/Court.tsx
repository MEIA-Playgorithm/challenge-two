import { lastName } from "../lib/format";

export type CourtStarter = { name: string; slot: string; position: string; minutes: number };

// Half court seen from above, basket at the bottom. G slots up top, F on the wings, C under the basket.
const SPOTS: Record<string, [number, number][]> = {
  G: [
    [118, 92],
    [282, 92],
  ],
  F: [
    [62, 220],
    [338, 220],
  ],
  C: [[200, 256]],
};

export function Court({ starters, label }: { starters: CourtStarter[]; label: string }) {
  const used: Record<string, number> = { G: 0, F: 0, C: 0 };
  return (
    <svg viewBox="0 0 400 380" width="100%" role="img" aria-label={label} style={{ maxHeight: 330, display: "block", margin: "0 auto" }}>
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
        const off = !s.position.includes(s.slot);
        return (
          <g key={s.name} transform={`translate(${x} ${y})`}>
            <circle r="31" fill="var(--floor)" stroke={off ? "var(--amber)" : "var(--mint)"} strokeWidth="3" strokeDasharray={off ? "5 3" : undefined} />
            <text textAnchor="middle" y="0" fontSize="24" fontWeight="700" fill="var(--chalk)" className="svg-num">
              {s.minutes}
            </text>
            <text textAnchor="middle" y="16" fontSize="12" fill="var(--dim)">
              min
            </text>
            <text textAnchor="middle" y="52" fontSize="20" fontWeight="600" fill="var(--chalk)">
              {lastName(s.name)}
            </text>
            <text textAnchor="middle" y="70" fontSize="15" fill={off ? "var(--amber)" : "var(--dim)"} fontWeight={off ? 700 : 400}>
              {off ? `${s.position.split("-")[0]} at ${s.slot}` : `${s.slot} slot`}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
