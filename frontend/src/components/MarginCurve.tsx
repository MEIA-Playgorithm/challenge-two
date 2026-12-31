// Where the final margin can land: the likely margin and its usual error, as 1 hill. Our wins are on our side of the
// screen (left, in our colour) and theirs on their side (right, in their colour), so our part of the hill is the win chance.
import { marginWords } from "../lib/reasons";

const W = 480;
const H = 112;
const FLOOR = 60;
const SPAN = 36; // points to each side of a level game

export function MarginCurve({ margin, sigma, us, them }: { margin: number; sigma: number; us: string; them: string }) {
  const X = (m: number) => W / 2 - (m / SPAN) * (W / 2);
  const Y = (m: number) => FLOOR - Math.exp(-((m - margin) ** 2) / (2 * sigma * sigma)) * (FLOOR - 8);
  const side = (from: number, to: number) => {
    const steps = Array.from({ length: 49 }, (_, i) => from + ((to - from) * i) / 48);
    return `M${X(from)} ${FLOOR}${steps.map((m) => `L${X(m).toFixed(1)} ${Y(m).toFixed(1)}`).join("")}L${X(to)} ${FLOOR}Z`;
  };
  const n = Math.abs(Math.round(margin));
  const likely = n === 0 ? "a level game" : `${margin > 0 ? us : them} by ${n}`;
  const usual = `From ${marginWords(margin - sigma)} to ${marginWords(margin + sigma)} is normal`;
  return (
    <svg className="margin-curve" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Most likely ${likely}. ${usual}.`}>
      <path d={side(SPAN, 0)} fill="var(--us)" />
      <path d={side(0, -SPAN)} fill="var(--them)" />
      <line x1={W / 2} x2={W / 2} y1="0" y2={FLOOR} stroke="var(--floor)" strokeWidth="3" />
      <circle cx={X(margin)} cy={Y(margin)} r="4" fill="var(--chalk)" />
      <text x={W / 2} y={FLOOR + 23} textAnchor="middle" fontSize="19" fontWeight="700" fill="var(--chalk)">
        {n === 0 ? "A level game" : likely}
      </text>
      <text x={W / 2} y={FLOOR + 46} textAnchor="middle" fontSize="17" fill="var(--dim)">
        {usual}
      </text>
    </svg>
  );
}
