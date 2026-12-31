import { useState } from "react";
import type { GamePlayer } from "../api";
import { nameList, playWords, shortNames } from "../lib/format";
import { PlayerAvatar } from "./Media";
import { why } from "./Missing";

const LIKELY = 0.75; // a higher chance to play is not a doubt
const SHOWN = 15; // minutes per game, to have a face at once
const REGULAR = 10; // minutes per game

// The faces of the players who are in doubt or out, from the one who plays most. The last circle opens the others.
export function Faces({ players, minutes = false, size = 50, first: most = 4 }: { players: GamePlayer[]; minutes?: boolean; size?: number; first?: number }) {
  const [all, setAll] = useState(false);
  // The players in doubt come first: the coach still has to decide about them.
  // Almost nobody is sure 100%, so a regular who is likely to play is no news here.
  const doubt = (p: GamePlayer) => ((p.play_chance ?? 0) < LIKELY && (p.minutes ?? 0) >= REGULAR ? playWords(p) : null) ?? (p.availability > 0 && p.play_chance == null && p.status && !["Available", "Probable"].includes(p.status) ? p.status : null);
  const byMinutes = players.slice().sort((a, b) => (b.minutes ?? 0) - (a.minutes ?? 0));
  const out = [...byMinutes.filter((p) => doubt(p)), ...byMinutes.filter((p) => p.availability === 0 && !doubt(p))];
  // The first circles are for the players who matter; the others wait behind the last circle.
  const first = out.filter((p) => doubt(p) || (p.minutes ?? 0) >= SHOWN).slice(0, most);
  const more = out.filter((p) => !first.includes(p));
  const names = shortNames(players);
  return (
    <ul className={all ? "all" : undefined}>
      {(all ? out : first).map((p) => (
        <li key={p.player_id} title={why(p)}>
          <PlayerAvatar id={p.player_id} size={size} />
          <b>{names.get(p.player_id)}</b>
          {(doubt(p) ?? (all && playWords(p))) && <span className="face-chance">{doubt(p) ?? playWords(p)}</span>}
          {minutes && <span className="num dim">{(p.minutes ?? 0).toFixed(0)} min</span>}
        </li>
      ))}
      {more.length > 0 && (
        <li>
          <button className="more-out" aria-expanded={all} aria-label={all ? "Show fewer players" : `Show ${more.length} more: ${nameList(more.map((p) => names.get(p.player_id) ?? p.name))}`} onClick={() => setAll(!all)}>
            {all ? "Less" : `+${more.length}`}
          </button>
        </li>
      )}
      {out.length === 0 && <li>Nobody</li>}
    </ul>
  );
}
