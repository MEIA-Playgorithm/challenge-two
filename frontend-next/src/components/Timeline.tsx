import { lastName } from "../lib/format";

// The 48 minutes as 12 blocks of 4. A filled cell is on court. A cell with a bar on its left edge and an
// arrow is where the player enters.
export function Timeline({
  lineups,
  players,
  starters,
  minutes,
}: {
  lineups: string[][];
  players: { id: string; name: string }[];
  starters: Set<string>;
  minutes: Map<string, number>;
}) {
  const blocks = lineups.length;
  return (
    <div style={{ overflowX: "auto" }}>
      <table className="table timeline" aria-label="Who is on court in each 4-minute block">
        <thead>
          <tr>
            <th scope="col">Player</th>
            {Array.from({ length: blocks }, (_, b) => (
              <th key={b} scope="col" className={`tl-h${b % 3 === 0 ? " q" : ""}`}>
                {b % 3 === 0 ? <span className="tl-q">Q{b / 3 + 1}</span> : null}
                <span className="tl-min">{b * 4}'</span>
              </th>
            ))}
            <th className="r" scope="col">
              Grid
            </th>
            <th className="r" scope="col">
              Plan
            </th>
          </tr>
        </thead>
        <tbody>
          {players.map((p) => {
            const onCourt = lineups.map((l) => l.includes(p.id));
            const grid = onCourt.filter(Boolean).length * 4;
            const plan = minutes.get(p.id) ?? 0;
            return (
              <tr key={p.id}>
                <th scope="row" className="name" style={{ position: "static", background: "none", color: "var(--chalk)", fontSize: 14 }}>
                  {lastName(p.name)} {starters.has(p.id) && <span className="dim" style={{ fontWeight: 400 }}>starter</span>}
                </th>
                {onCourt.map((on, b) => {
                  const enters = on && (b === 0 || !onCourt[b - 1]);
                  return (
                    <td key={b} className={`tl-c${b % 3 === 0 ? " q" : ""}`}>
                      <span className={`tl-cell${on ? " on" : ""}${enters ? " in" : ""}`} aria-label={on ? (enters ? "enters" : "on court") : "bench"} role="img">
                        {enters ? "›" : ""}
                      </span>
                    </td>
                  );
                })}
                <td className="r num">{grid}</td>
                <td className={`r num ${grid === plan ? "mint" : "ball"}`}>
                  {plan} {grid === plan ? "✓" : "≠"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
