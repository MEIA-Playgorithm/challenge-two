import { PlayerAvatar } from "./Media";
// Plan controls of the Game plan page: the minutes table with the choice for each player, and the style of play
// (a fixed style or a mix from comparisons in pairs).
import { useEffect, useRef, useState } from "react";
import { getProfiles, postAhp, type GamePlayers, type Lock, type Locks, type PlanResult, type Priorities as PrioritiesResult, type ProfileName, type Stat, type Weights } from "../api";
import { useResource } from "../hooks/useResource";
import { pct, signed } from "../lib/format";
import { Segmented, Src, Term } from "./ui";

// Why the rule leaves a player out: his status on the injury report, or the games he missed.
const outReason = (p: GamePlayers["players"][number] | undefined) =>
  !p || p.availability ? "" : p.status ? `${p.status} on the injury report` : `Missed the last ${p.missed_games === 10 ? "10 or more" : p.missed_games} games`;

// before: the plan to compare with. applied: the choices that the shown plan already counts. dirty: the coach changed something since.
type MinutesProps = {
  result: PlanResult;
  before: PlanResult | null;
  applied: Locks;
  dirty: boolean;
  locks: Locks;
  setLock: (id: string, l: Lock | "free") => void;
  roster: GamePlayers;
};

export function MinutesTable({ result, before, applied, dirty, locks, setLock, roster }: MinutesProps) {
  const minutes = new Map(result.plan?.minutes.map((m) => [m.player_id, m.minutes]) ?? []);
  const starters = new Set(result.plan?.starters.map((s) => s.player_id) ?? []);
  const earlier = before?.plan ? new Map(before.plan.minutes.map((m) => [m.player_id, m.minutes])) : null;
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
            <th>Your choice</th>
            <th>
              <Src k="planMinutes">Minutes</Src>{" "}
              <span className="faint help">
                (white line: <Src k="minutes">expected</Src>)
              </span>
            </th>
            <th className="r help">
              <Src k="vpm">Impact</Src>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((p) => {
            const m = minutes.get(p.player_id);
            const lock = locks[p.player_id] ?? "free";
            const waiting = lock !== (applied[p.player_id] ?? "free");
            const change = earlier ? (m ?? 0) - (earlier.get(p.player_id) ?? 0) : 0;
            const known = roster.players.find((x) => x.player_id === p.player_id);
            const reason = outReason(known);
            const joined = known?.joined ?? false; // with no choice he leaves the plan again
            const reportOut = p.availability === 0; // the backend leaves him out with no lock; Can play and Starter override it
            return (
              <tr key={p.player_id} className={waiting ? "plan-waiting" : m === undefined ? "muted" : undefined}>
                <td>
                  <div className="player-cell">
                    <PlayerAvatar id={p.player_id} size={32} />
                    <div>
                      <div className="name">
                        {p.name} <span className="dim" style={{ fontWeight: 400 }}>{p.position}</span>
                      </div>
                      <div className="sub">
                        {waiting ? (
                          <b className="ball">Plan not updated</b>
                        ) : (
                          <>
                            {starters.has(p.player_id) ? "Starter" : m ? "Bench" : joined && !m ? "New, not in this plan" : lock === "out" ? "Out, your choice" : reason ? <Src k="availability">{reason}</Src> : "Does not play in this plan"}
                            {lineupModel && starters.has(p.player_id) && p.lineup_coefficient === null && ", little data on him as a starter"}
                            {p.tired && (
                              <>
                                {", "}
                                <Term k="tired">played yesterday</Term>
                              </>
                            )}
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                </td>
                <td data-label="Your choice" className="plan-locks">
                  <Segmented
                    small
                    label={`Your choice for ${p.name}`}
                    value={lock}
                    onChange={(v) => setLock(p.player_id, v)}
                    options={
                      joined
                        ? [
                            { value: "in", label: "App decides" },
                            { value: "starter", label: "Starts" },
                            { value: "free", label: "Remove" },
                          ]
                        : [
                            { value: "free", label: reportOut ? "Out" : "App decides" },
                            ...(reportOut ? [{ value: "in" as const, label: "Can play" }] : []),
                            { value: "starter", label: "Starts" },
                            ...(reportOut ? [] : [{ value: "out" as const, label: "Out" }]),
                          ]
                    }
                  />
                </td>
                <td className={dirty ? "num stale" : "num"} data-label="Minutes" style={{ whiteSpace: "nowrap" }}>
                  <span className="mins" aria-hidden="true">
                    {m !== undefined && <span className={starters.has(p.player_id) ? "starter" : undefined} style={{ width: `${(m / max) * 100}%` }} />}
                    <i style={{ left: `${Math.min(1, p.predicted_minutes / max) * 100}%` }} />
                  </span>{" "}
                  <b style={{ display: "inline-block", width: 26, textAlign: "right" }}>{m ?? 0}</b>{" "}
                  <span className={`plan-change ${change > 0 ? "mint" : "ball"}`}>
                    {change !== 0 && (
                      <>
                        {signed(change, 0)}
                        <span className="sr-only"> against the plan before</span>
                      </>
                    )}
                  </span>
                </td>
                <td className="r num help" data-label="Impact">{p.value_per_minute.toFixed(2)}</td>
              </tr>
            );
          })}
          {noPrediction.map((p) => (
            <tr key={p.player_id} className="muted">
              <td>
                <div className="name">{p.name}</div>
                <div className="sub">No earlier game, so the app cannot plan him</div>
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
                <b>{total}</b> of {result.limits.total} minutes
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
  playmaking: "Passing",
  custom: "My mix",
};

const STAT_NAME: Record<Stat, string> = { points: "Scoring", rebounds: "Rebounding", assists: "Passing" };

const PAIRS: [Stat, Stat][] = [
  ["points", "rebounds"],
  ["points", "assists"],
  ["rebounds", "assists"],
];

// suggested: the mix of the recommended plan, drawn as a mark on each bar.
export function Priorities({ profile, initialPairs, suggested, setProfile }: { suggested: Weights; profile: ProfileName | Weights; initialPairs: number[] | null; setProfile: (p: ProfileName | Weights, pairs: number[] | null) => void }) {
  const profiles = useResource(getProfiles, []);
  const [failed, setFailed] = useState(false);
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
        setFailed(false);
        if (r.consistent) setProfile(r.weights, pairs);
      })
      .catch(() => {
        if (!live) return;
        setAhp(null);
        setFailed(true);
      });
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, pairs]);

  // The bars show the weights of the plan, so rejected pairs do not move them.
  const accepted = typeof profile === "string" ? profiles.data?.find((p) => p.name === profile)?.weights : profile;
  const weights: Weights | undefined = mode === "custom" ? (ahp?.consistent ? ahp.weights : accepted) : profiles.data?.find((p) => p.name === mode)?.weights;

  return (
    <section className="board style-mix" aria-labelledby="prio-h">
      <header>
        <h2 id="prio-h">
          <Term k="priorities">What should count most?</Term>
        </h2>
      </header>
      <Segmented
        small
        label="Style of play"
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
          <p className="dim plan-small">Move each line to the side that matters more tonight. The middle means the same.</p>
          <div className="goal-pairs">
            {PAIRS.map(([a, b], i) => (
              <label key={a + b}>
                <span className="goal-ends">
                  <b>{STAT_NAME[a]}</b>
                  <b>{STAT_NAME[b]}</b>
                </span>
                <input
                  type="range"
                  min={-8}
                  max={8}
                  value={-(pairs[i] ?? 0)}
                  aria-label={`${STAT_NAME[a]} against ${STAT_NAME[b]}`}
                  aria-valuetext={describePair(STAT_NAME[a], STAT_NAME[b], pairs[i] ?? 0)}
                  onChange={(e) => {
                    touched.current = true;
                    setPairs((ps) => ps.map((x, j) => (j === i ? -Number(e.target.value) : x)));
                  }}
                />
                <span className="faint">{describePair(STAT_NAME[a], STAT_NAME[b], pairs[i] ?? 0)}</span>
              </label>
            ))}
          </div>
          {ahp && !ahp.consistent && (
            <p className="ball plan-small" role="status">
              <Term k="cr">Your answers contradict each other</Term>, so the last mix that made sense stays. Change 1 of them.
            </p>
          )}
          {failed && (
            <p className="ball plan-small" role="alert">
              Could not read your answers. Move a line to try again.
            </p>
          )}
        </div>
      )}
      {weights && (
        <div className="weights" style={{ marginTop: 12 }} aria-label="How much each stat counts">
          {(["points", "rebounds", "assists"] as const).map((k) => (
            <div key={k}>
              <span>{STAT_NAME[k]}</span>
              <span className="track">
                <span style={{ width: `${weights[k] * 100}%` }} />
                <u style={{ left: `${suggested[k] * 100}%` }} />
              </span>
              <span className="num r">{mode === "custom" ? <Src k="ahp">{pct(weights[k])}</Src> : pct(weights[k])}</span>
            </div>
          ))}
          <p className="tile-key">
            <span>
              <i /> Your mix
            </span>
            <span>
              <u /> What the app suggests tonight
            </span>
          </p>
          <p className="dim">The style changes who plays. It does not raise the win chance by itself.</p>
        </div>
      )}
    </section>
  );
}

// The answer to 1 comparison, in words: v is 0 for the same, or the times minus 1 in favour of a (above 0) or b.
export function describePair(a: string, b: string, v: number) {
  if (v === 0) return "Both matter the same";
  return `${v > 0 ? a : b} matters ${Math.abs(v) + 1} times as much`;
}
