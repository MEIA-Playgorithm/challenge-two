import { useState } from "react";
import { getTradePlayers, type GamePlayers, type Lock } from "../api";
import { useResource } from "../hooks/useResource";
import { lastName, nameList } from "../lib/format";
import { useReplay } from "../state/replay";

type Props = { gameId: string; roster: GamePlayers; added: string[]; waiting: boolean; setLock: (id: string, lock: Lock | "free") => void };

// Adds a player of another team to the plan, for the first games after a trade: the app only knows who played for us.
export function AddPlayer({ gameId, roster, added, waiting, setLock }: Props) {
  const { team, teams } = useReplay();
  const [open, setOpen] = useState(false);
  const [from, setFrom] = useState("");
  const others = Object.entries(teams)
    .filter(([id]) => id !== team.id)
    .sort((a, b) => a[1].city.localeCompare(b[1].city));
  const joined = added.map((id) => roster.players.find((p) => p.player_id === id)).filter((p) => p !== undefined);
  return (
    <div className="add-player">
      <button className="linklike" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? "Close" : "Add a player who just joined"}
      </button>
      {joined.length > 0 && (
        <p className="plan-small" role="status">
          <b className="mint">{nameList(joined.map((p) => lastName(p.name)))}</b> {joined.length === 1 ? "is" : "are"} new in your team.{" "}
          {waiting && "Press Update the plan to count the change."}
        </p>
      )}
      {open && (
        <div className="add-form">
          <label>
            <span>He comes from</span>
            <select value={from} onChange={(e) => setFrom(e.target.value)}>
              <option value="">Choose a team</option>
              {others.map(([id, t]) => (
                <option key={id} value={id}>
                  {t.city} {t.name}
                </option>
              ))}
            </select>
          </label>
          {from && (
            <Pick
              key={from}
              gameId={gameId}
              from={from}
              taken={added}
              onPick={(id) => {
                setLock(id, "in");
                setOpen(false);
                setFrom("");
              }}
            />
          )}
        </div>
      )}
    </div>
  );
}

function Pick({ gameId, from, taken, onPick }: { gameId: string; from: string; taken: string[]; onPick: (id: string) => void }) {
  const { team } = useReplay();
  const theirs = useResource(() => getTradePlayers(team.id, gameId, from), [team.id, gameId, from]);
  const players = (theirs.data?.players ?? []).filter((p) => p.prediction && !taken.includes(p.player_id));
  if (theirs.status === "error") return <p className="ball plan-small">Could not load the players. Choose the team again.</p>;
  return (
    <label>
      <span>Player</span>
      <select value="" disabled={!theirs.data} onChange={(e) => e.target.value && onPick(e.target.value)}>
        <option value="">{theirs.data ? "Choose a player" : "Loading the players"}</option>
        {players.map((p) => (
          <option key={p.player_id} value={p.player_id}>
            {p.name}, {p.position}
            {p.availability ? "" : p.status ? ` (${p.status} on the injury report)` : ` (missed the last ${p.missed_games} games)`}
          </option>
        ))}
      </select>
    </label>
  );
}
