import type { WinChance } from "../api";
import { SMALL_PUSH, reasonsOf } from "../lib/reasons";

// The reasons of a win chance in 2 lists: what helps us, and what helps them. most: the longest list to show.
export function Reasons({ w, us, them, most = 5 }: { w: WinChance; us: string; them: string; most?: number }) {
  const shown = reasonsOf(w, us, them).filter((r) => Math.abs(r.points) >= SMALL_PUSH);
  const lists = [
    { title: `Helps ${us}`, tone: "mint", mark: "▲", rows: shown.filter((r) => r.points > 0).slice(0, most) },
    { title: `Helps ${them}`, tone: "ball", mark: "▼", rows: shown.filter((r) => r.points < 0).slice(0, most) },
  ];
  return (
    <div className="office-reasons">
      {lists.map((l) => (
        <div key={l.title}>
          <h3 className={l.tone}>
            <span aria-hidden="true">{l.mark}</span> {l.title}
          </h3>
          {l.rows.length === 0 ? (
            <p className="dim">Nothing that matters.</p>
          ) : (
            <ul>
              {l.rows.map((r) => (
                <li key={r.text}>
                  <span>{r.text}</span>
                  <span className={`num ${l.tone}`}>{Math.abs(r.points).toFixed(1)} pts</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      ))}
    </div>
  );
}
