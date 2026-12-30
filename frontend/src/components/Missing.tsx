import { Link } from "react-router-dom";
import type { GamePlayer } from "../api";
import { shortReason } from "../lib/reasons";
import { PlayerAvatar } from "./Media";

const REGULAR = 10; // minutes per game: under this, a missing player is only counted

const why = (p: GamePlayer) =>
  p.status_reason ? shortReason(p.status_reason) : p.missed_games ? `Missed the last ${p.missed_games === 1 ? "game" : `${p.missed_games >= 10 ? "10 or more" : p.missed_games} games`}` : "On the injury report";

// Who does not play and who is in doubt, the players with the most minutes first.
export function Missing({ players, linked, most = 4 }: { players: GamePlayer[]; linked?: boolean; most?: number }) {
  const byMinutes = players.slice().sort((a, b) => (b.minutes ?? 0) - (a.minutes ?? 0));
  const out = byMinutes.filter((p) => p.availability === 0);
  const doubt = byMinutes.filter((p) => p.availability > 0 && p.status && p.status !== "Available");
  const regulars = out.filter((p) => (p.minutes ?? 0) >= REGULAR);
  const rows = [...regulars, ...doubt];
  const others = out.length - regulars.length;
  return (
    <>
      {rows.length === 0 && <p>No regular player is out or in doubt.</p>}
      <ul className="office-missing">
        {rows.slice(0, most).map((p) => (
          <li key={p.player_id}>
            <PlayerAvatar id={p.player_id} size={30} />
            <span>
              {linked ? <Link to={`/season/player/${p.player_id}`}>{p.name}</Link> : <b>{p.name}</b>}
              <small title={why(p)}>{why(p)}</small>
            </span>
            <span className={`badge ${p.availability === 0 ? "bad" : "warn"}`}>{p.availability === 0 ? "Out" : p.status}</span>
          </li>
        ))}
      </ul>
      {(rows.length > most || others > 0) && (
        <p className="faint office-small">
          {rows.length > most && `And ${rows.length - most} more out or in doubt. `}
          {others > 0 && `${others} who ${others === 1 ? "plays" : "play"} under ${REGULAR} minutes ${others === 1 ? "is" : "are"} also out.`}
        </p>
      )}
    </>
  );
}
