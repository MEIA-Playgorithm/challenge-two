import { useState } from "react";
import { getClosing, type ClosingPlan, type Risk } from "../api";
import { ClosingMap } from "../components/ClosingMap";
import { Await, Segmented, Src, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, pct } from "../lib/format";
import { useReplay } from "../state/replay";

const RISKS: { value: Risk; label: string }[] = [
  { value: "careful", label: "Careful" },
  { value: "normal", label: "Normal" },
  { value: "bold", label: "Bold" },
];
const STEP_MINUTES = 2;

const place = (lead: number) => (lead > 0 ? `Ahead by ${lead}` : lead < 0 ? `Behind by ${-lead}` : "Tied");

// The Last quarter tab of the hub: at each score and time, can the starters rest? An MDP answers it from real games.
export function PlanClosing({ gameId, oppCity }: { gameId: string; oppCity: string }) {
  const { team } = useReplay();
  const [risk, setRisk] = useState<Risk>("careful");
  const plan = useResource(() => getClosing(team.id, gameId, risk), [team.id, gameId, risk]);
  return (
    <Await r={plan} what="the last quarter">
      {(p) => <Closing p={p} risk={risk} setRisk={setRisk} oppCity={oppCity} />}
    </Await>
  );
}

function Closing({ p, risk, setRisk, oppCity }: { p: ClosingPlan; risk: Risk; setRisk: (r: Risk) => void; oppCity: string }) {
  const { team, games, opponent } = useReplay();
  const [step, setStep] = useState(3);
  const [lead, setLead] = useState(20);
  const [pastId, setPastId] = useState(""); // a game already played, drawn on the map
  const past = p.past.find((g) => g.game_id === pastId);
  const decided = p.past.filter((g) => g.rest_step !== null);
  const label = (id: string) => {
    const g = games.find((x) => x.game_id === id);
    return g ? `${day(g.date)} ${g.home ? "vs" : "at"} ${opponent(g.opponent_id).abbr}` : id;
  };
  const moment = p.moments[step]!;
  const at = p.leads.indexOf(lead);
  const most = p.leads[p.leads.length - 1]!;
  const rests = moment.rests[at]!;
  const lost = Math.max(0, (moment.play[at]! - moment.rest[at]!) * 100);
  // The usual minutes of the starters from this moment to the end, added over the 5 of them.
  const saved = p.moments.slice(step).reduce((sum, m) => sum + STEP_MINUTES * m.usual_starters, 0);
  const limit = lead < 0 ? moment.limits.behind : moment.limits.ahead;
  return (
    <div className="hub-closing">
      <section className="board" aria-labelledby="closing-h">
        <header>
          <h2 id="closing-h">When can the starters rest?</h2>
          <span className="note">Click the map to pick a moment</span>
        </header>
        <ClosingMap
          plan={p}
          step={step}
          lead={lead}
          us={team.city}
          past={past}
          onPick={(s, l) => {
            setPastId("");
            setStep(s);
            setLead(l);
          }}
        />
        <div className="closing-key">
          <span>
            <i style={{ background: "var(--mint)", opacity: 0.5 }} />
            Rest, ahead
          </span>
          <span>
            <i style={{ background: "var(--ball)", opacity: 0.5 }} />
            Rest, behind
          </span>
          <span>
            <i className="line" />
            <Src k="closingCoach">Real coaches take out half of their starters</Src>
          </span>
        </div>
      </section>

      <section className="board closing-advice" aria-labelledby="moment-h">
        <h2 id="moment-h" className="sr-only">
          Advice for this moment
        </h2>
        {decided.length > 0 && (
          <div className="closing-past">
            <p>
              <b>Your {p.past.length} games so far.</b> The rule said rest in <Src k="closingProof">{decided.length}</Src>. From there your starters still played{" "}
              <Src k="closingProof">
                <b className="ball">{decided.reduce((sum, g) => sum + g.starter_minutes_after, 0)}</b>
              </Src>{" "}
              minutes in total. The result turned in <Src k="closingProof">{decided.filter((g) => g.turned).length}</Src>.
            </p>
            <label className="closing-pick">
              <span className="dim">Show a game</span>
              <select className="select" value={pastId} onChange={(e) => setPastId(e.target.value)}>
                <option value="">None: pick a moment</option>
                {[...decided].reverse().map((g) => (
                  <option key={g.game_id} value={g.game_id}>
                    {label(g.game_id)}, {g.won ? "won" : "lost"} by {Math.abs(g.leads[g.leads.length - 1]!)}: {g.starter_minutes_after} min
                  </option>
                ))}
              </select>
            </label>
          </div>
        )}
        {past && past.rest_step !== null ? (
          <div role="status">
            <p className="verdict">
              {place(past.leads[past.rest_step]!)}, {p.moments[past.rest_step]!.minutes_left} minutes left: <b className="mint">time to rest</b>
            </p>
            <p className="dim" style={{ marginTop: 6 }}>
              {label(past.game_id)}. The line is the real score, and the yellow dot is the first moment when the rule says rest. The starters still played{" "}
              <span className="num">{past.starter_minutes_after}</span> minutes in total. {team.city} {past.won ? "won" : "lost"}
              {past.turned ? ", so the result turned." : ", so the result did not turn."}
            </p>
          </div>
        ) : (
          <>
        <label className="slider-row">
          <span>Minutes left</span>
          <input
            type="range"
            min={0}
            max={p.moments.length - 1}
            value={step}
            aria-valuetext={`${moment.minutes_left} minutes left`}
            onChange={(e) => setStep(Number(e.target.value))}
          />
          <b className="num">{moment.minutes_left}</b>
        </label>
        <label className="slider-row">
          <span>Score against {oppCity}</span>
          <input type="range" min={-most} max={most} value={lead} aria-valuetext={place(lead)} onChange={(e) => setLead(Number(e.target.value))} />
          <b className="num">{lead > 0 ? `+${lead}` : lead}</b>
        </label>
        <div role="status">
          <p className="verdict">
            {place(lead)}, {moment.minutes_left} minutes left:{" "}
            <Src k="closing">
              <b className={rests ? "mint" : "ball"}>{rests ? "rest the starters" : "keep playing"}</b>
            </Src>
          </p>
          <p className="dim" style={{ marginTop: 6 }}>
            {rests ? (
              <>
                Rest costs <Src k="closing">{lost < 0.05 ? "under 0.1" : lost.toFixed(1)}</Src> points of a <Src k="closing">{pct(moment.play[at]!, 1)}</Src> win chance and saves up to{" "}
                <span className="num">{Math.round(saved)}</span> starter minutes.
              </>
            ) : (
              <>
                Win chance <Src k="closing">{pct(moment.play[at]!, 1)}</Src> if they play the next 2 minutes, <Src k="closing">{pct(moment.rest[at]!, 1)}</Src> if they rest.
                {limit !== null && lead !== 0 && ` The rule says rest from ${limit} points.`}
              </>
            )}{" "}
            Real coaches keep <Src k="closingCoach">{moment.coach[at]!.toFixed(1)}</Src> starters on court here.
          </p>
        </div>
          </>
        )}
        <div>
          <Segmented small label="Risk" value={risk} onChange={setRisk} options={RISKS} />
          <p className="faint" style={{ fontSize: 13, marginTop: 6 }}>
            Pays {(p.price * 1000).toFixed(1)} points of win chance for 10 starter minutes. If the lead shrinks, they come back.
          </p>
        </div>
        <div className="strip">
          <p style={{ fontSize: 14 }}>
            <b>Tested on {p.season}.</b> The rule said rest in <Src k="closingProof">{p.proof.team_games.toLocaleString("en")}</Src> team games, and the result turned in{" "}
            <Src k="closingProof">
              <b className="mint">{p.proof.turned}</b>
            </Src>
            . The starters still played <Src k="closingProof">{p.proof.starter_minutes_after.toFixed(0)}</Src> more minutes in total, on average.
          </p>
          <p className="faint" style={{ fontSize: 13, marginTop: 6 }}>
            The <Term k="mdp">MDP</Term> has {p.states} states and uses the predicted margin of this game. It ignores fouls and injuries.
          </p>
        </div>
      </section>
    </div>
  );
}
