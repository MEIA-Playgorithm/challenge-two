import { useState } from "react";
import { DEMO_GAME_ID, MY_TEAM_ID, getGamePlayers, postTradeEvaluate, type PlanResult, type ProfileName, type TradeResult } from "../api";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { Await, Empty, ErrorState, Loading, Segmented, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { lastName, signed } from "../lib/format";
import { useReplay } from "../state/replay";

export function TradesView() {
  const { games, opponent } = useReplay();
  const demo = games.find((g) => g.game_id === DEMO_GAME_ID);
  const ours = useResource(() => getGamePlayers(MY_TEAM_ID, DEMO_GAME_ID), []);
  const theirs = useResource(() => getGamePlayers(demo?.opponent_id ?? "", DEMO_GAME_ID), [demo?.opponent_id]);
  const [out, setOut] = useState<string[]>([]);
  const [inn, setIn] = useState<string[]>([]);
  const [profile, setProfile] = useState<ProfileName>("balanced");
  const [result, setResult] = useState<{ status: "idle" | "loading" | "ok" | "error"; data?: TradeResult; detail?: string; status_code?: number }>({ status: "idle" });
  const toggle = (list: string[], set: (v: string[]) => void, id: string) => set(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  const evaluate = () => {
    setResult({ status: "loading" });
    postTradeEvaluate({ team_id: MY_TEAM_ID, game_id: DEMO_GAME_ID, out, in: inn, profile })
      .then((data) => setResult({ status: "ok", data }))
      .catch((e: { detail?: string; status?: number }) => setResult({ status: "error", detail: e.detail ?? String(e), status_code: e.status }));
  };
  const names = new Map([...(ours.data?.players ?? []), ...(theirs.data?.players ?? [])].map((p) => [p.player_id, p.name]));
  const oppName = demo ? opponent(demo.opponent_id).name : "Miami";
  const delta = result.data?.value_change;

  return (
    <div className="page">
      <section className="answer">
        <div>
          <h1>
            {result.status === "ok" && delta !== undefined ? (
              <>
                This trade {delta >= 0 ? "adds" : "costs"}{" "}
                <Src k="trade">
                  <b>{Math.abs(delta).toFixed(1)}</b>
                </Src>{" "}
                plan value, an estimate.
              </>
            ) : (
              <>What changes if we trade?</>
            )}
          </h1>
          <p className="sub">
            Pick players to send and to receive. The models and the plan run before and after, for the game of 6 February 2026. No salary check. Every number is an
            estimate.
          </p>
        </div>
      </section>

      <div className="trades-grid fill">
        <section className="board" aria-labelledby="send-h">
          <header>
            <h2 id="send-h" className="with-media">
              <TeamLogo id={MY_TEAM_ID} size={26} /> Send from Boston
            </h2>
          </header>
          <Await r={ours} what="Boston players">
            {(d) => (
              <fieldset style={{ border: 0, padding: 0, margin: 0, display: "grid", gap: 6 }}>
                <legend className="sr-only">Players to send</legend>
                {d.players
                  .filter((p) => p.prediction)
                  .map((p) => (
                    <label key={p.player_id} style={{ display: "flex", gap: 8, alignItems: "center" }}>
                      <input type="checkbox" checked={out.includes(p.player_id)} onChange={() => toggle(out, setOut, p.player_id)} />
                      <PlayerAvatar id={p.player_id} size={30} />
                      {p.name} <span className="dim">{p.position}</span>
                      {p.status === "Out" && <span className="badge bad">Out</span>}
                    </label>
                  ))}
              </fieldset>
            )}
          </Await>
        </section>
        <section className="board" aria-labelledby="get-h">
          <header>
            <h2 id="get-h" className="with-media">
              {demo && <TeamLogo id={demo.opponent_id} size={26} />} Receive from {oppName}
            </h2>
            <span className="note">Other teams are not in the prototype data</span>
          </header>
          <Await r={theirs} what={`${oppName} players`}>
            {(d) => (
              <fieldset style={{ border: 0, padding: 0, margin: 0, display: "grid", gap: 6 }}>
                <legend className="sr-only">Players to receive</legend>
                {d.players
                  .filter((p) => p.prediction)
                  .map((p) => (
                    <label key={p.player_id} style={{ display: "flex", gap: 8, alignItems: "center" }}>
                      <input type="checkbox" checked={inn.includes(p.player_id)} onChange={() => toggle(inn, setIn, p.player_id)} />
                      <PlayerAvatar id={p.player_id} size={30} />
                      {p.name} <span className="dim">{p.position}</span>
                    </label>
                  ))}
              </fieldset>
            )}
          </Await>
        </section>

        <section className="board" aria-labelledby="res-h">
          <header>
            <h2 id="res-h">Before and after</h2>
          </header>
          <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap", marginBottom: 14 }}>
            <Segmented
              small
              label="Priority profile"
              value={profile}
              onChange={setProfile}
              options={(["balanced", "scoring", "rebounding", "playmaking"] as const).map((v) => ({ value: v, label: v[0]!.toUpperCase() + v.slice(1) }))}
            />
            <button className="btn primary" onClick={evaluate} disabled={!out.length && !inn.length}>
              Evaluate trade
            </button>
          </div>
          {result.status === "idle" && <Empty title="No trade yet">Tick at least one player on either side, then evaluate.</Empty>}
          {result.status === "loading" && <Loading what="both plans" />}
          {result.status === "error" && <ErrorState detail={result.detail ?? ""} status={result.status_code} retry={evaluate} />}
          {result.status === "ok" && result.data && (
            <>
              <p style={{ marginBottom: 12 }}>
                Sending {out.map((id) => names.get(id)).join(", ") || "nobody"}, receiving {inn.map((id) => names.get(id)).join(", ") || "nobody"}: plan value{" "}
                <Src k="trade">
                  <b className={delta! >= 0 ? "mint" : "ball"}>{signed(delta!)}</b>
                </Src>{" "}
                (estimate).
              </p>
              <div className="grid-2">
                <PlanSummary title="Before (estimate)" r={result.data.before} names={names} />
                <PlanSummary title="After (estimate)" r={result.data.after} names={names} highlight={new Set(inn)} />
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}

function PlanSummary({ title, r, names, highlight }: { title: string; r: PlanResult; names: Map<string, string>; highlight?: Set<string> }) {
  if (!r.plan) return <Empty title={title}>{r.lock_error}</Empty>;
  const starters = new Set(r.plan.starters.map((s) => s.player_id));
  return (
    <div className="board sunk" style={{ padding: 12 }}>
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
