// Grey shapes in the size of the content, for the time before the answer.
type Kind = "rows" | "bars" | "text" | "gauge" | "ring" | "court" | "tiles" | "chart" | "faces";

export function Bones({ kind = "rows", n = 6 }: { kind?: Kind; n?: number }) {
  const many = Array.from({ length: n }, (_, i) => i);
  if (kind === "gauge" || kind === "ring")
    return (
      <div className="bones-gauge" aria-hidden="true">
        <svg viewBox="0 0 200 112">
          <path d="M16 100 A84 84 0 0 1 184 100" fill="none" strokeWidth="16" strokeLinecap="round" />
        </svg>
        {kind === "gauge" && <i className="bones-ends" />}
      </div>
    );
  return (
    <div className={`bones bones-${kind}`} aria-hidden="true">
      {many.map((i) => (
        <i key={i} style={kind === "text" || kind === "bars" ? { width: `${[92, 74, 84, 62][i % 4]}%` } : undefined} />
      ))}
    </div>
  );
}
