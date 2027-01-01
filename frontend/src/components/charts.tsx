import { useRef } from "react";
import type { SeasonGame } from "../api";
import { useSize } from "../hooks/useSize";
import { TeamLogo } from "./Media";
import { Src } from "./ui";
import type { SourceKey } from "../lib/sources";
import { day, pct, signed } from "../lib/format";

// The season as a ribbon: one bar per game, up for a win and down for a loss, by the margin.
// Games after the replay point are hollow and show no result. A click anywhere in the column of a game picks the point
// after that game.
export function SeasonRibbon({
  games,
  played,
  abbr,
  onPick,
}: {
  games: SeasonGame[];
  played: number;
  abbr: (id: string) => string;
  onPick?: (playedAfter: number) => void;
}) {
  // Drawn at the size of its box, so it can shrink without shrinking its text.
  const box = useRef<HTMLDivElement>(null);
  const { width: W, height: boxHeight } = useSize(box, 1000, 168);
  const height = boxHeight - 18;
  const n = Math.max(games.length, 1);
  const step = W / n;
  const mid = height / 2;
  const scale = (mid - 4) / 25;
  const months: { x: number; label: string }[] = [];
  games.forEach((g, i) => {
    const m = g.date.slice(0, 7);
    if (i === 0 || games[i - 1]?.date.slice(0, 7) !== m) months.push({ x: i * step, label: day(g.date, false).split(" ")[1] ?? m });
  });
  return (
    <div ref={box} className="ribbon">
    <svg viewBox={`0 0 ${W} ${boxHeight}`} role="img" aria-label={`Season results: ${played} of ${games.length} games played`}>
      <line x1="0" x2={W} y1={mid} y2={mid} stroke="var(--line-strong)" />
      {games.map((g, i) => {
        const x = i * step + 1;
        const w = Math.max(2, step - 2);
        const column = <rect x={i * step} y={0} width={step} height={height} fill="transparent" />;
        if (i >= played) {
          return (
            <g key={g.game_id} onClick={() => onPick?.(i + 1)} style={{ cursor: onPick ? "pointer" : undefined }}>
              <title>{`${day(g.date)} ${g.home ? "vs" : "at"} ${abbr(g.opponent_id)}: not played yet`}</title>
              {column}
              <rect x={x} y={mid - 2} width={w} height={4} fill="var(--line)" />
            </g>
          );
        }
        const margin = g.team_score - g.opponent_score;
        const h = Math.max(4, Math.min(25, Math.abs(margin)) * scale);
        const won = margin > 0;
        return (
          <g key={g.game_id} onClick={() => onPick?.(i + 1)} style={{ cursor: onPick ? "pointer" : undefined }}>
            <title>{`${day(g.date)} ${g.home ? "vs" : "at"} ${abbr(g.opponent_id)}: ${won ? "won" : "lost"} ${g.team_score}-${g.opponent_score}${g.overtime ? " in overtime" : ""}`}</title>
            {column}
            <rect x={x} y={won ? mid - h : mid} width={w} height={h} rx={Math.min(3, w / 3)} fill={won ? "var(--us)" : "var(--loss)"} />
            {/* A cut near the end: the real margin is larger than the bar can show. */}
            {Math.abs(margin) > 25 && <rect x={x - 1} y={won ? mid - h + 4 : mid + h - 6} width={w + 2} height={2} fill="var(--floor)" />}
          </g>
        );
      })}
      {played < games.length && <g transform={`translate(${played * step}, 0)`}>
        <line y1="2" y2={height} stroke="var(--chalk)" strokeWidth="2" />
        <text x={played > n * 0.85 ? -6 : 6} y="12" fontSize="13" fill="var(--chalk)" fontWeight="700" textAnchor={played > n * 0.85 ? "end" : "start"}>
          Today
        </text>
      </g>}
      {/* On a phone, October is too short for its own label: a label needs 28 pixels. */}
      {months.filter((m, i) => i === months.length - 1 || months[i + 1]!.x - m.x >= 28).map((m) => (
        <text key={m.label + m.x} x={m.x + 2} y={height + 14} fontSize="12" fill="var(--dim)">
          {m.label}
        </text>
      ))}
    </svg>
    </div>
  );
}

// Win chance as a split bar between the two teams.
// usId and themId add the team logos next to the names.
export function WinBar({ p, us, them, src = "win", extra, usId, themId }: { p: number; us: string; them: string; src?: SourceKey; extra?: string; usId?: string; themId?: string }) {
  const shown = Number((p * 100).toFixed(0)); // the second number is 100 minus this one, so both add up
  return (
    <div role="img" aria-label={`${us} ${shown}%, ${them} ${100 - shown}%`}>
      <div className="win-numbers">
        <span className="win-side">
          <Src k={src} extra={extra}>
            <b className="us num">{pct(p)}</b>
          </Src>
          <span className="with-media">
            {usId && <TeamLogo id={usId} size={18} />}
            {us}
          </span>
        </span>
        <span className="win-side">
          <Src k={src} extra={extra}>
            <b className="them num">{100 - shown}%</b>
          </Src>
          <span className="with-media">
            {them}
            {themId && <TeamLogo id={themId} size={18} />}
          </span>
        </span>
      </div>
      <div className="win-bar">
        <span style={{ width: `${p * 100}%` }} />
        <span />
      </div>
    </div>
  );
}

// Contributions in points of margin, as bars left (against) and right (for) of a centre line.
export function DriverBars({ drivers }: { drivers: { label: string; points: number }[] }) {
  if (!drivers?.length) return <p className="faint" style={{ fontSize: 14 }}>The model explanation is not available yet.</p>;
  const max = Math.max(2, ...drivers.map((d) => Math.abs(d.points)));
  return (
    <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 6 }}>
      {drivers.map((d) => {
        const w = (Math.abs(d.points) / max) * 50;
        const up = d.points >= 0;
        return (
          <li key={d.label} style={{ display: "grid", gap: 4 }}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 12, fontSize: 14 }}>
              <span>{d.label}</span>
              <Src k="win" extra="This bar is one input's push on the predicted margin, in points.">
                <span className={`num ${up ? "us" : "them"}`} style={{ whiteSpace: "nowrap", fontWeight: 600 }}>
                  {up ? "▲" : "▼"} {signed(d.points, 1)}
                </span>
              </Src>
            </div>
            <div style={{ position: "relative", height: 8, background: "var(--floor-sunk)", }} aria-hidden="true">
              <div style={{ position: "absolute", left: "50%", top: -3, bottom: -3, width: 1, background: "var(--line-strong)" }} />
              <div
                style={{
                  position: "absolute",
                  top: 0,
                  bottom: 0,
                  left: up ? "50%" : `${50 - w}%`,
                  width: `${w}%`,
                  background: up ? "var(--us)" : "var(--them)",
                }}
              />
            </div>
          </li>
        );
      })}
    </ul>
  );
}

export function Histogram({
  bars,
  marks = [],
  highlightFrom,
  label,
}: {
  bars: { x: number; y: number }[];
  marks?: { x: number; label: string }[];
  highlightFrom?: number | null;
  label: string;
}) {
  // Drawn at the size of its box, so its text keeps its size on a phone.
  const box = useRef<HTMLDivElement>(null);
  const { width: W, height } = useSize(box, 640, 400);
  const pad = { l: 8, r: 8, t: 22, b: 24 };
  if (!bars.length) return null;
  const xs = bars.map((b) => b.x);
  const lo = Math.min(...xs);
  const hi = Math.max(...xs);
  const bw = (W - pad.l - pad.r) / (hi - lo + 1);
  const maxY = Math.max(...bars.map((b) => b.y));
  const X = (x: number) => pad.l + (x - lo) * bw;
  const Y = (y: number) => pad.t + (1 - y / maxY) * (height - pad.t - pad.b);
  return (
    <div ref={box} className="histogram">
    <svg viewBox={`0 0 ${W} ${height}`} role="img" aria-label={label}>
      {bars.map((b) => {
        const hit = highlightFrom !== null && highlightFrom !== undefined && b.x >= highlightFrom;
        return (
          <rect key={b.x} x={X(b.x) + (bw - Math.min(bw - 2, 60)) / 2} y={Y(b.y)} width={Math.min(bw - 2, 60)} height={height - pad.b - Y(b.y)} fill={hit ? "var(--us)" : "var(--line-strong)"}>
            <title>{`${b.x} wins: ${pct(b.y, 1)}`}</title>
          </rect>
        );
      })}
      {bars
        .filter((b) => bars.length <= 12 || b.x % 5 === 0)
        .map((b) => (
          <text key={b.x} x={X(b.x) + bw / 2} y={height - 6} textAnchor="middle" fontSize="12" fill="var(--dim)">
            {b.x}
          </text>
        ))}
      {marks.map((m) => (
        <g key={m.label} transform={`translate(${X(m.x) + bw / 2},0)`}>
          <line y1={pad.t - 4} y2={height - pad.b} stroke="var(--chalk)" strokeDasharray="3 3" />
          <text y={pad.t - 8} textAnchor="middle" fontSize="13" fill="var(--chalk)" fontWeight="700">
            {m.label}
          </text>
        </g>
      ))}
    </svg>
    </div>
  );
}

export function LineChart({
  series,
  label,
  height = 120,
  yLabel,
}: {
  series: { name: string; values: number[]; color: string; dashed?: boolean }[];
  label: string;
  height?: number;
  yLabel?: (v: number) => string;
}) {
  const W = 480;
  const pad = { l: 44, r: 8, t: 8, b: 20 };
  const all = series.flatMap((s) => s.values);
  if (!all.length) return null;
  const lo = Math.min(...all);
  const hi = Math.max(...all);
  const span = hi - lo || 1;
  const n = Math.max(...series.map((s) => s.values.length));
  const X = (i: number) => pad.l + (i / Math.max(1, n - 1)) * (W - pad.l - pad.r);
  const Y = (v: number) => pad.t + (1 - (v - lo) / span) * (height - pad.t - pad.b);
  return (
    <svg viewBox={`0 0 ${W} ${height}`} width="100%" role="img" aria-label={label}>
      {[lo, hi].map((v) => (
        <g key={v}>
          <line x1={pad.l} x2={W - pad.r} y1={Y(v)} y2={Y(v)} stroke="var(--line)" />
          <text x={pad.l - 6} y={Y(v) + 4} textAnchor="end" fontSize="12" fill="var(--dim)">
            {yLabel ? yLabel(v) : v.toFixed(1)}
          </text>
        </g>
      ))}
      <text x={W - pad.r} y={height - 4} textAnchor="end" fontSize="12" fill="var(--dim)">
        generation {n}
      </text>
      {series.map((s) => (
        <polyline
          key={s.name}
          fill="none"
          stroke={s.color}
          strokeWidth="2"
          strokeDasharray={s.dashed ? "4 4" : undefined}
          points={s.values.map((v, i) => `${X(i)},${Y(v)}`).join(" ")}
        />
      ))}
    </svg>
  );
}

// Square plot with a diagonal: calibration bins or a ROC curve.
export function DiagonalPlot({
  points,
  label,
  xLabel,
  yLabel,
  dots = true,
}: {
  points: { x: number; y: number; n?: number }[];
  label: string;
  xLabel: string;
  yLabel: string;
  dots?: boolean;
}) {
  const S = 240;
  const p = 36;
  const X = (v: number) => p + v * (S - p - 8);
  const Y = (v: number) => S - p - v * (S - p - 8);
  const maxN = Math.max(1, ...points.map((pt) => pt.n ?? 1));
  return (
    <div className="plot">
    <svg viewBox={`0 0 ${S} ${S}`} width="100%" className="plot-svg" role="img" aria-label={label}>
      <rect x={X(0)} y={Y(1)} width={X(1) - X(0)} height={Y(0) - Y(1)} fill="none" stroke="var(--line)" />
      <line x1={X(0)} y1={Y(0)} x2={X(1)} y2={Y(1)} stroke="var(--line-strong)" strokeDasharray="4 4" />
      {dots ? (
        points.map((pt) => (
          <circle key={pt.x} cx={X(pt.x)} cy={Y(pt.y)} r={3 + 5 * Math.sqrt((pt.n ?? 1) / maxN)} fill="var(--mint)" fillOpacity="0.75" stroke="var(--floor)">
            <title>{`said ${pct(pt.x)}, happened ${pct(pt.y)}${pt.n ? `, ${pt.n} games` : ""}`}</title>
          </circle>
        ))
      ) : (
        <polyline fill="none" stroke="var(--mint)" strokeWidth="2.5" points={points.map((pt) => `${X(pt.x)},${Y(pt.y)}`).join(" ")} />
      )}
      {[0, 0.5, 1].map((v) => (
        <g key={v} fontSize="11" fill="var(--dim)">
          <text x={X(v)} y={Y(0) + 13} textAnchor={v === 1 ? "end" : "middle"}>
            {v * 100}%
          </text>
          <text x={X(0) - 4} y={Y(v) + (v === 1 ? 9 : 4)} textAnchor="end">
            {v * 100}
          </text>
        </g>
      ))}
      {dots &&
        points
          .filter((pt) => pt.n !== undefined && pt.n < 30)
          .map((pt, i, few) => (
            // A dot close to the one before it has its label 1 line higher, and a dot at the right edge has it on the left.
            <text
              key={pt.x}
              x={X(pt.x) + (pt.x > 0.8 ? -7 : 7)}
              y={Y(pt.y) - 7 - (i > 0 && Math.abs(pt.x - few[i - 1]!.x) < 0.2 && Math.abs(pt.y - few[i - 1]!.y) < 0.08 ? 12 : 0)}
              textAnchor={pt.x > 0.8 ? "end" : "start"}
              fontSize="10.5"
              fill="var(--dim)"
            >
              {pt.n} {pt.n === 1 ? "game" : "games"}
            </text>
          ))}
      <text x={S / 2 + 10} y={S - 2} textAnchor="middle" fontSize="12" fill="var(--dim)">
        {xLabel}
      </text>
      <text transform={`translate(10 ${S / 2 - 10}) rotate(-90)`} textAnchor="middle" fontSize="12" fill="var(--dim)">
        {yLabel}
      </text>
    </svg>
    </div>
  );
}

// The errors of a model against the number of rows it learned from. The rows are on a log scale.
export function LearningCurve({ points, format }: { points: { rows: number; train: number; validation: number }[]; format: (v: number) => string }) {
  const box = useRef<HTMLDivElement>(null);
  const { width: W, height: H } = useSize(box, 420, 200);
  const left = 44;
  const right = 14;
  const values = points.flatMap((d) => [d.train, d.validation]);
  const low = Math.min(...values);
  const high = Math.max(...values);
  const first = Math.log(points[0]!.rows);
  const last = Math.log(points[points.length - 1]!.rows);
  const X = (rows: number) => left + ((Math.log(rows) - first) / (last - first || 1)) * (W - left - right);
  const Y = (v: number) => 12 + ((high - v) / (high - low || 1)) * (H - 52);
  const short = (rows: number) => (rows >= 1000 ? `${+(rows / 1000).toFixed(rows < 10000 ? 1 : 0)}k` : String(rows));
  const end = points[points.length - 1]!;
  // A point next to the last one has no label of its own.
  const labelled = points.filter((d) => d === end || X(end.rows) - X(d.rows) > 44);
  return (
    <>
      <div className="learning-key">
        <span className="mint">● Validation season</span> <span className="ball">● Rows it learned from</span>
      </div>
      <div ref={box} className="learning">
        <svg
          viewBox={`0 0 ${W} ${H}`}
          role="img"
          aria-label={`Learning curve. With all ${end.rows.toLocaleString("en")} rows the error is ${format(end.validation)} on the validation season and ${format(end.train)} on the train rows.`}
        >
          {[high, (high + low) / 2, low].map((v) => (
            <g key={v}>
              <line x1={left} x2={W - right} y1={Y(v)} y2={Y(v)} stroke="var(--line)" />
              <text x={left - 6} y={Y(v) + 4} textAnchor="end" fontSize="12" fill="var(--dim)">
                {format(v)}
              </text>
            </g>
          ))}
          {(["train", "validation"] as const).map((k) => (
            <g key={k} fill={k === "train" ? "var(--ball)" : "var(--mint)"}>
              <polyline fill="none" stroke="currentColor" color={k === "train" ? "var(--ball)" : "var(--mint)"} strokeWidth="2.5" points={points.map((d) => `${X(d.rows)},${Y(d[k])}`).join(" ")} />
              {points.map((d) => (
                <circle key={d.rows} cx={X(d.rows)} cy={Y(d[k])} r={3.5}>
                  <title>{`${d.rows.toLocaleString("en")} rows: ${format(d[k])}`}</title>
                </circle>
              ))}
            </g>
          ))}
          {labelled.map((d, i) => (
            <text key={d.rows} x={X(d.rows)} y={H - 20} textAnchor={i === 0 ? "start" : i === labelled.length - 1 ? "end" : "middle"} fontSize="12" fill="var(--dim)">
              {short(d.rows)}
            </text>
          ))}
          <text x={(W + left) / 2} y={H - 4} textAnchor="middle" fontSize="12" fill="var(--dim)">
            rows it learned from
          </text>
        </svg>
      </div>
    </>
  );
}

export function Scatter({
  points,
  label,
  xLabel,
  yLabel,
  colors,
}: {
  points: { x: number; y: number; label: string; short?: string; group: string }[];
  label: string;
  xLabel: string;
  yLabel: string;
  colors: Record<string, string>;
}) {
  const W = 560;
  const H = 320;
  const p = 30;
  const xs = points.map((d) => d.x);
  const ys = points.map((d) => d.y);
  const [x0, x1, y0, y1] = [Math.min(...xs) - 0.4, Math.max(...xs) + 0.4, Math.min(...ys) - 0.4, Math.max(...ys) + 0.4];
  const X = (v: number) => p + ((v - x0) / (x1 - x0)) * (W - 2 * p);
  const Y = (v: number) => H - p - ((v - y0) / (y1 - y0)) * (H - 2 * p);
  const shapes = Object.keys(colors);
  const placed: { x: number; y: number; width: number }[] = [];
  const labelY = (x: number, y: number, text: string) => {
    const width = text.length * 6.5;
    let at = y;
    while (placed.some((p) => Math.abs(p.y - at) < 12 && x < p.x + p.width && p.x < x + width)) at += 12;
    placed.push({ x, y: at, width });
    return at;
  };
  return (
    <div className="plot">
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={label}>
      <rect x={p} y={p} width={W - 2 * p} height={H - 2 * p} fill="none" stroke="var(--line)" />
      {points.map((d) => {
        const shape = shapes.indexOf(d.group);
        const cx = X(d.x);
        const cy = Y(d.y);
        const c = colors[d.group] ?? "var(--dim)";
        return (
          <g key={d.label}>
            <title>{`${d.label}: ${d.group}`}</title>
            {shape === 0 ? (
              <circle cx={cx} cy={cy} r={5} fill={c} />
            ) : shape === 2 ? (
              <path d={`M${cx} ${cy - 6} L${cx + 6} ${cy + 5} L${cx - 6} ${cy + 5} Z`} fill={c} />
            ) : (
              <rect x={cx - 4.5} y={cy - 4.5} width={9} height={9} fill={c} transform={shape === 3 ? `rotate(45 ${cx} ${cy})` : undefined} />
            )}
            {(d.short ?? d.label) && (
              <text x={cx + 8} y={labelY(cx + 8, cy + 4, d.short ?? d.label)} fontSize="12" fill="var(--chalk)">
                {d.short ?? d.label}
              </text>
            )}
          </g>
        );
      })}
      <text x={W / 2} y={H - 8} textAnchor="middle" fontSize="12" fill="var(--dim)">
        {xLabel}
      </text>
      <text transform={`translate(12 ${H / 2}) rotate(-90)`} textAnchor="middle" fontSize="12" fill="var(--dim)">
        {yLabel}
      </text>
    </svg>
    </div>
  );
}

// Horizontal bars to compare a few values on one scale; the first is the reference.
// fromZero: the bars start at 0, so 2 values that are nearly the same also look nearly the same.
export function CompareBars({
  rows,
  format,
  lowerIsBetter = false,
  fromZero = false,
  bestLabel = "best",
}: {
  rows: { name: string; value: number; tag?: string }[];
  format: (v: number) => string;
  lowerIsBetter?: boolean;
  fromZero?: boolean;
  bestLabel?: string;
}) {
  const vals = rows.map((r) => r.value);
  const lo = Math.min(...vals);
  const hi = Math.max(...vals);
  const floor = fromZero ? Math.min(0, lo) : lo - (hi - lo || Math.abs(lo) * 0.05 || 1) * 0.6;
  const best = lowerIsBetter ? lo : hi;
  return (
    <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 8 }}>
      {rows.map((r) => {
        const w = ((r.value - floor) / (hi - floor || 1)) * 100;
        const isBest = r.value === best;
        return (
          <li key={r.name} style={{ display: "grid", gridTemplateColumns: "minmax(120px, 1fr) 2fr auto", gap: 10, alignItems: "center", fontSize: 14 }}>
            <span>
              {r.name} {r.tag && <span className="dim">{r.tag}</span>}
            </span>
            <span style={{ height: 10, background: "var(--floor-sunk)"}} aria-hidden="true">
              <span style={{ display: "block", height: "100%", width: `${w}%`, background: isBest ? "var(--mint)" : "var(--line-strong)" }} />
            </span>
            <span className="num" style={{ fontWeight: isBest ? 700 : 500, minWidth: 64, textAlign: "right" }}>
              {format(r.value)} {isBest && <span className="mint">{bestLabel}</span>}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
