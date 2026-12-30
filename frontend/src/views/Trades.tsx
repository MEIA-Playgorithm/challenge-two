import { useState } from "react";
import { Link } from "react-router-dom";
import { getGamePlayers, postTrade, type GamePlayers, type PlanResult, type ProfileName, type SeasonGame, type TradeRequest } from "../api";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { Await, Empty, Segmented, Src } from "../components/ui";
import { useResource, type Resource } from "../hooks/useResource";
import { day, lastName, signed } from "../lib/format";
import { useReplay } from "../state/replay";

export function TradesView() {
  const { nextGame } = useReplay();
  if (!nextGame) {
    return (
      <div className="page">
        <Empty title="No game left for a trade" action={<Link className="btn" to="/">Move the replay point</Link>}>
          The replay point is after the last game of the season.
        </Empty>
      </div>
    );
  }
  return <Trade key={nextGame.game_id} game={nextGame} />; // the key clears the picks when the game changes
}

function Trade({ game }: { game: SeasonGame }) {
  const { team, opponent } = useReplay();
  const opp = opponent(game.opponent_id);
  const ours = useResource(() => getGamePlayers(team.id, game.game_id), [team.id]);
  const theirs = useResource(() => getGamePlayers(game.opponent_id, game.game_id), []);
  const [send, setSend] = useState<string[]>([]);
  const [receive, setReceive] = useState<string[]>([]);
  const [profile, setProfile] = useState<ProfileName>("balanced");
  const [request, setRequest] = useState<TradeRequest | null>(null); // the trade on screen; a new pick clears it
  const result = useResource(() => (request ? postTrade(team.id, game.game_id, request) : Promise.resolve(null)), [request]);
  const toggle = (set: (f: (list: string[]) => string[]) => void) => (id: string) => {
    set((list) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]));
    setRequest(null);
  };
  const names = new Map([...(ours.data?.players ?? []), ...(theirs.data?.players ?? [])].map((p) => [p.player_id, p.name]));
  const delta = request && result.status === "ok" ? (result.data?.value_change ?? null) : null;

  return (
    <div className="page">
      <section className="answer">
        <div>
          <h1>
            {delta !== null ? (
              <>
                This trade {delta >= 0 ? "adds" : "costs"}{" "}
                <Src k="trade">
                  <b>{Math.abs(delta).toFixed(1)}</b>
                </Src>{" "}
                plan score, an estimate.
              </>
            ) : (
              <>What changes if we trade?</>
            )}
          </h1>
          <p className="sub">
            Pick players to send and to receive. The plan runs before and after, for the game {game.home ? "vs" : "at"} {opp.city} on {day(game.date)}. No salary check. Every number is an estimate.
          </p>
        </div>
      </section>

      <div className="trades-grid fill">
        <section className="board" aria-labelledby="send-h">
          <header>
            <h2 id="send-h" className="with-media">
              <TeamLogo id={team.id} size={26} /> Send from {team.city}
            </h2>
          </header>
          <Picks r={ours} what={`${team.city} players`} legend="Players to send" picked={send} onToggle={toggle(setSend)} />
        </section>
        <section className="board" aria-labelledby="get-h">
          <header>
            <h2 id="get-h" className="with-media">
              <TeamLogo id={game.opponent_id} size={26} /> Receive from {opp.name}
            </h2>
            <span className="note">Players of the next opponent</span>
          </header>
          <Picks r={theirs} what={`${opp.name} players`} legend="Players to receive" picked={receive} onToggle={toggle(setReceive)} />
        </section>

        <section className="board" aria-labelledby="res-h">
          <h2 id="res-h" className="sr-only">Before and after</h2>
          <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap", marginBottom: 10 }}>
            <Segmented
              small
              label="Priority profile"
              value={profile}
              onChange={(v) => {
                setProfile(v);
                setRequest(null);
              }}
              options={(["balanced", "scoring", "rebounding", "playmaking"] as const).map((v) => ({ value: v, label: v[0]!.toUpperCase() + v.slice(1) }))}
            />
            <button className={`btn primary ${!request && (send.length || receive.length) ? "float" : ""}`} onClick={() => setRequest({ send, receive, profile })} disabled={!send.length && !receive.length}>
              Evaluate trade
            </button>
          </div>
          {!request ? (
            <Empty title="No trade yet">Tick at least one player on either side, then evaluate.</Empty>
          ) : (
            <Await r={result} what="both plans">
              {(data) =>
                data && (
                  <>
                    <p style={{ marginBottom: 8 }}>
                      Sending {send.map((id) => names.get(id)).join(", ") || "nobody"}, receiving {receive.map((id) => names.get(id)).join(", ") || "nobody"}:{" "}
                      {data.value_change === null ? (
                        "no comparison, because one of the 2 plans does not exist."
                      ) : (
                        <>
                          plan score{" "}
                          <Src k="trade">
                            <b className={data.value_change >= 0 ? "mint" : "ball"}>{signed(data.value_change)}</b>
                          </Src>{" "}
                          (estimate).
                        </>
                      )}
                    </p>
                    <div className="grid-2">
                      <PlanSummary title="Before (estimate)" r={data.before} names={names} />
                      <PlanSummary title="After (estimate)" r={data.after} names={names} highlight={new Set(receive)} />
                    </div>
                  </>
                )
              }
            </Await>
          )}
        </section>
      </div>
    </div>
  );
}

// The players of one team with a prediction, each with a tick box.
function Picks({ r, what, legend, picked, onToggle }: { r: Resource<GamePlayers>; what: string; legend: string; picked: string[]; onToggle: (id: string) => void }) {
  return (
    <Await r={r} what={what}>
      {(d) => (
        <div className="scroll">
          <fieldset style={{ border: 0, padding: 0, margin: 0, display: "grid", gap: 6 }}>
            <legend className="sr-only">{legend}</legend>
            {d.players
              .filter((p) => p.prediction)
              .map((p) => (
                <label key={p.player_id} style={{ display: "flex", gap: 8, alignItems: "center" }}>
                  <input type="checkbox" checked={picked.includes(p.player_id)} onChange={() => onToggle(p.player_id)} />
                  <PlayerAvatar id={p.player_id} size={30} />
                  {p.name} <span className="dim">{p.position}</span>
                  {p.availability === 0 && <span className="badge bad">Out</span>}
                </label>
              ))}
          </fieldset>
        </div>
      )}
    </Await>
  );
}

function PlanSummary({ title, r, names, highlight }: { title: string; r: PlanResult; names: Map<string, string>; highlight?: Set<string> }) {
  if (!r.plan) return <Empty title={title}>{r.lock_error}</Empty>;
  const starters = new Set(r.plan.starters.map((s) => s.player_id));
  return (
    <div className="board sunk">
      <h3 style={{ fontFamily: "var(--font-display)", fontSize: 18 }}>
        {title}:{" "}
        <Src k="plan">
          <span className="num">{r.plan.objective.toFixed(1)}</span>
        </Src>
      </h3>
      <table className="table" style={{ marginTop: 6 }}>
        <tbody>
          {r.plan.minutes.map((m) => (
            <tr key={m.player_id}>
              <td>
                <span className="with-media">
                  <PlayerAvatar id={m.player_id} size={22} />
                  <span>
                    {lastName(names.get(m.player_id) ?? m.player_id)} {starters.has(m.player_id) && <span className="dim">starter</span>}{" "}
                    {highlight?.has(m.player_id) && <span className="badge info">new</span>}
                  </span>
                </span>
              </td>
              <td className="r num">{m.minutes}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
