import { lastName } from "../lib/format";
import { PlayerAvatar } from "./Media";

// The 48 minutes as 12 blocks of 4. A filled cell is on court. A cell with a bar on its left edge and an
// arrow is where the player enters.
export function Timeline({
  lineups,
  players,
  starters,
  minutes,
  selected,
  onSelect,
}: {
  lineups: string[][];
  players: { id: string; name: string }[];
  starters: Set<string>;
  minutes: Map<string, number>;
  // The block shown on the game clock. A click on a block header selects it.
  selected?: number;
  onSelect?: (block: number) => void;
}) {
  const blocks = lineups.length;
  return (
    <div style={{ overflowX: "auto" }}>
      <table className="table timeline" aria-label="Who is on court in each 4-minute block">
        <thead>
          <tr>
            <th scope="col">Player</th>
            {Array.from({ length: blocks }, (_, b) => (
              <th key={b} scope="col" className={`tl-h${b % 3 === 0 ? " q" : ""}${b === selected ? " sel" : ""}`}>
                {b % 3 === 0 ? <span className="tl-q">Q{b / 3 + 1}</span> : null}
                {onSelect ? (
                  <button className="tl-min tl-pick" onClick={() => onSelect(b)} aria-pressed={b === selected} aria-label={`Show minute ${b * 4} on the court`}>
                    {b * 4}'
                  </button>
                ) : (
                  <span className="tl-min">{b * 4}'</span>
                )}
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
                  <span className="with-media">
                    <PlayerAvatar id={p.id} size={24} />
                    <span>
                      {lastName(p.name)} {starters.has(p.id) && <span className="dim" style={{ fontWeight: 400 }}>starter</span>}
                    </span>
                  </span>
                </th>
                {onCourt.map((on, b) => {
                  const enters = on && (b === 0 || !onCourt[b - 1]);
                  return (
                    <td key={b} className={`tl-c${b % 3 === 0 ? " q" : ""}${b === selected ? " sel" : ""}`}>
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
