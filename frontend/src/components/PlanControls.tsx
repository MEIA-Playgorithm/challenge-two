import { PlayerAvatar } from "./Media";
// Plan controls of the game plan hub: the minutes table with its locks, and the coach priorities
// (a fixed profile or AHP pair judgments).
import { useEffect, useRef, useState, type ReactNode } from "react";
import { getProfiles, postAhp, type GamePlayers, type Lock, type Locks, type PlanResult, type Priorities as PrioritiesResult, type ProfileName, type Stat, type Weights } from "../api";
import { useResource } from "../hooks/useResource";
import { pct } from "../lib/format";
import { Segmented, Src, Term } from "./ui";

// Why the rule leaves a player out: his status on the injury report, or the games he missed.
const outReason = (p: GamePlayers["players"][number] | undefined) =>
  !p || p.availability ? "" : p.status ? `, ${p.status} on the report` : `, missed the last ${p.missed_games} games`;

export function MinutesTable({ result, locks, setLock, roster }: { result: PlanResult; locks: Locks; setLock: (id: string, l: Lock | "free") => void; roster: GamePlayers }) {
  const minutes = new Map(result.plan?.minutes.map((m) => [m.player_id, m.minutes]) ?? []);
  const starters = new Set(result.plan?.starters.map((s) => s.player_id) ?? []);
  const max = result.limits.max_player;
  const rows = [...result.players].sort((a, b) => (minutes.get(b.player_id) ?? -1) - (minutes.get(a.player_id) ?? -1) || b.value_per_minute - a.value_per_minute);
  const noPrediction = roster.players.filter((p) => !p.prediction);
  // The mark makes sense only when the starting-five model knows some of the players.
  const lineupModel = result.players.some((p) => p.lineup_coefficient !== null);
  const total = [...minutes.values()].reduce((a, b) => a + b, 0);
  return (
    <div className="scroll" tabIndex={0} role="region" aria-label="Minutes by player">
      <table className="table fold">
        <thead>
          <tr>
            <th>Player</th>
            <th>Lock</th>
            <th>
              <Src k="planMinutes">Minutes</Src>{" "}
              <span className="faint">
                (tick: <Src k="minutes">predicted</Src>)
              </span>
            </th>
            <th className="r">
              <Src k="vpm">Value/min</Src>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((p) => {
            const m = minutes.get(p.player_id);
            const lock = locks[p.player_id] ?? "free";
            const reportOut = p.availability === 0; // the backend leaves him out with no lock; Can play and Starter override it
            return (
              <tr key={p.player_id} className={m === undefined ? "muted" : undefined}>
                <td>
                  <div className="player-cell">
                    <PlayerAvatar id={p.player_id} size={32} />
                    <div>
                      <div className="name">
                        {p.name} <span className="dim" style={{ fontWeight: 400 }}>{p.position}</span>
                      </div>
                      <div className="sub">
                        {starters.has(p.player_id) ? "Starter" : m ? "Bench" : lock === "out" ? "Locked out" : "Not in the rotation"}
                        {lineupModel && starters.has(p.player_id) && p.lineup_coefficient === null && ", no starting-five data"}
                        {p.tired && (
                          <>
                            {", "}
                            <Term k="tired">tired</Term>
                          </>
                        )}
                        {lock === "free" && p.availability < 0.5 && (
                          <>
                            , <Src k="availability">{pct(p.availability)}</Src> to play{outReason(roster.players.find((x) => x.player_id === p.player_id))}
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                </td>
                <td data-label="Lock">
                  <Segmented
                    small
                    label={`Lock for ${p.name}`}
                    value={lock}
                    onChange={(v) => setLock(p.player_id, v)}
                    options={[
                      { value: "free", label: reportOut ? "Out (rule)" : "Free" },
                      ...(reportOut ? [{ value: "in" as const, label: "Can play" }] : []),
                      { value: "starter", label: "Starter" },
                      ...(reportOut ? [] : [{ value: "out" as const, label: "Out" }]),
                    ]}
                  />
                </td>
                <td className="num" data-label="Minutes" style={{ whiteSpace: "nowrap" }}>
                  <span className="mins" aria-hidden="true">
                    {m !== undefined && <span className={starters.has(p.player_id) ? "starter" : undefined} style={{ width: `${(m / max) * 100}%` }} />}
                    <i style={{ left: `${Math.min(1, p.predicted_minutes / max) * 100}%` }} />
                  </span>{" "}
                  <b style={{ display: "inline-block", width: 26, textAlign: "right" }}>{m ?? 0}</b>
                </td>
                <td className="r num" data-label="Value/min">{p.value_per_minute.toFixed(2)}</td>
              </tr>
            );
          })}
          {noPrediction.map((p) => (
            <tr key={p.player_id} className="muted">
              <td>
                <div className="name">{p.name}</div>
                <div className="sub">No earlier game, left out of the plan</div>
              </td>
              <td colSpan={3}>{p.status ? `${p.status}: ${p.status_reason ?? ""}` : ""}</td>
            </tr>
          ))}
        </tbody>
        {result.plan && (
          <tfoot>
            <tr>
              <td className="name">Total</td>
              <td />
              <td className="num">
                <b>{total}</b> of {result.limits.total} {total === result.limits.total ? "✓" : ""}
              </td>
              <td />
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}

const PROFILE_LABEL: Record<ProfileName | "custom", string> = {
  balanced: "Balanced",
  scoring: "Scoring",
  rebounding: "Rebounding",
  playmaking: "Playmaking",
  custom: "Custom",
};

const PAIRS: [Stat, Stat][] = [
  ["points", "rebounds"],
  ["points", "assists"],
  ["rebounds", "assists"],
];

// children: what the plan does with the weights, below them.
export function Priorities({ profile, initialPairs, setProfile, children }: { profile: ProfileName | Weights; initialPairs: number[] | null; setProfile: (p: ProfileName | Weights, pairs: number[] | null) => void; children: ReactNode }) {
  const profiles = useResource(getProfiles, []);
  const [mode, setMode] = useState<ProfileName | "custom">(typeof profile === "string" ? profile : "custom");
  const [pairs, setPairs] = useState<number[]>(initialPairs ?? [0, 0, 0]); // -8..8, negative favours the second stat
  const [ahp, setAhp] = useState<PrioritiesResult | null>(null);
  // Weights handed over by the game plan stay exact until the coach moves a slider.
  const touched = useRef(typeof profile === "string");

  useEffect(() => {
    if (mode !== "custom" || !touched.current) return;
    const toValue = (v: number) => (v >= 0 ? v + 1 : 1 / (1 - v));
    let live = true;
    postAhp({ pairs: PAIRS.map(([a, b], i) => ({ a, b, value: toValue(pairs[i] ?? 0) })) })
      .then((r) => {
        if (!live) return;
        setAhp(r);
        if (r.consistent) setProfile(r.weights, pairs);
      })
      .catch(() => live && setAhp(null));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, pairs]);

  // The bars show the weights of the plan, so rejected pairs do not move them.
  const accepted = typeof profile === "string" ? profiles.data?.find((p) => p.name === profile)?.weights : profile;
  const weights: Weights | undefined = mode === "custom" ? (ahp?.consistent ? ahp.weights : accepted) : profiles.data?.find((p) => p.name === mode)?.weights;

  return (
    <section className="board" aria-labelledby="prio-h">
      <header>
        <h2 id="prio-h">
          <Term k="priorities">Coach priorities</Term>
        </h2>
      </header>
      <Segmented
        small
        label="Priority profile"
        value={mode}
        onChange={(v) => {
          touched.current = true;
          setMode(v);
          if (v !== "custom") setProfile(v, null);
        }}
        options={(["balanced", "scoring", "rebounding", "playmaking", "custom"] as const).map((v) => ({ value: v, label: PROFILE_LABEL[v] }))}
      />
      {mode === "custom" && (
        <div style={{ display: "grid", gap: 8, marginTop: 12 }}>
          <p className="dim" style={{ fontSize: 13 }}>
            Compare in pairs (<Term k="ahp">AHP</Term>). Centre means equal, each end means 9 times as important.
          </p>
          {PAIRS.map(([a, b], i) => (
            <label key={a + b} style={{ display: "grid", gridTemplateColumns: "70px 1fr 70px", alignItems: "center", gap: 6, fontSize: 13 }}>
              <span style={{ textTransform: "capitalize" }}>{a}</span>
              <input
                type="range"
                min={-8}
                max={8}
                value={-(pairs[i] ?? 0)}
                aria-label={`${a} against ${b}`}
                aria-valuetext={describePair(a, b, pairs[i] ?? 0)}
                onChange={(e) => {
                  touched.current = true;
                  setPairs((ps) => ps.map((x, j) => (j === i ? -Number(e.target.value) : x)));
                }}
              />
              <span style={{ textTransform: "capitalize", textAlign: "right" }}>{b}</span>
            </label>
          ))}
          {ahp && (
            <p style={{ fontSize: 13 }} className={ahp.consistent ? "dim" : "ball"}>
              <Term k="cr">Consistency ratio</Term> {ahp.cr.toFixed(3)}:{" "}
              {ahp.consistent ? "accepted." : "0.1 or more, rejected. The plan keeps the last accepted weights."}
            </p>
          )}
        </div>
      )}
      {weights && (
        <div className="weights" style={{ marginTop: 12 }} aria-label="Weights">
          {(["points", "rebounds", "assists"] as const).map((k) => (
            <div key={k}>
              <span style={{ textTransform: "capitalize" }}>{k}</span>
              <span className="track">
                <span style={{ width: `${weights[k] * 100}%` }} />
              </span>
              <span className="num r">{mode === "custom" ? <Src k="ahp">{weights[k].toFixed(2)}</Src> : weights[k].toFixed(2)}</span>
            </div>
          ))}
        </div>
      )}
      {children}
    </section>
  );
}

function describePair(a: string, b: string, v: number) {
  if (v === 0) return `${a} and ${b} equal`;
  return v > 0 ? `${a} ${v + 1} times as important as ${b}` : `${b} ${1 - v} times as important as ${a}`;
}
