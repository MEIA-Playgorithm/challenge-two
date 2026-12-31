import { useState } from "react";
import { getClosing, type ClosingPlan, type Risk } from "../api";
import { ClosingMap } from "../components/ClosingMap";
import { PlanTabFrame } from "../components/Frame";
import { Await, Segmented, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, pct } from "../lib/format";
import { useReplay } from "../state/replay";

const RISKS: { value: Risk; label: string }[] = [
  { value: "careful", label: "Careful" },
  { value: "normal", label: "Normal" },
  { value: "bold", label: "Bold" },
];
const RISK_NOTE: Record<Risk, string> = {
  careful: "Rest only when it costs almost nothing.",
  normal: "Rest a little earlier, for a small cost.",
  bold: "Rest the earliest, for the largest cost.",
};
const STEP_MINUTES = 2;

const place = (lead: number) => (lead > 0 ? `Ahead by ${lead}` : lead < 0 ? `Behind by ${-lead}` : "Tied");

// The Last quarter tab of the hub: at each score and time, can the starters rest? The answer comes from real games.
export function PlanClosing({ gameId, oppCity }: { gameId: string; oppCity: string }) {
  const { team } = useReplay();
  const [risk, setRisk] = useState<Risk>("careful");
  const plan = useResource(() => getClosing(team.id, gameId, risk), [team.id, gameId, risk]);
  return (
    <Await r={plan} what="the last quarter" frame={<PlanTabFrame tab="closing" />}>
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
  const { ahead, behind } = moment.limits;
  const after = decided.reduce((sum, g) => sum + g.starter_minutes_after, 0);
  const turned = decided.filter((g) => g.turned).length;
  return (
    <div className="hub-closing">
      <section className="board" aria-labelledby="closing-h">
        <header>
          <h2 id="closing-h">When can the starters rest?</h2>
          <span className="note">Press the map to pick a moment</span>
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
          <span className="help"><i className="chip-us" /> Rest when you lead. <i className="chip-them" /> Rest when you trail. The numbers show from which lead.</span>
          <span>
            <i className="line" />
            <Src k="closingCoach">From here real coaches rest half of their starters</Src>
          </span>
        </div>
      </section>

      <section className="board closing-advice" aria-labelledby="moment-h">
        <h2 id="moment-h" className="sr-only">
          Advice for this moment
        </h2>
        {past && past.rest_step !== null ? (
          <div role="status">
            <p className="dim">{label(past.game_id)}</p>
            <p className="bench-big">
              You could rest them with {p.moments[past.rest_step]!.minutes_left} minutes left, {place(past.leads[past.rest_step]!).toLowerCase()}
            </p>
            <p style={{ marginTop: 6 }}>
              After that moment (the red dot), the 5 starters still played <b className="num">{past.starter_minutes_after}</b> minutes, added together. {team.city} {past.won ? "won" : "lost"}
              {past.turned ? ": the result changed after that moment." : ", as the score said at that moment."}
            </p>
            <button className="btn small" style={{ marginTop: 10 }} onClick={() => setPastId("")}>
              Back to tonight
            </button>
          </div>
        ) : (
          <>
            <div role="status">
              <p className="dim">
                {place(lead)}, {moment.minutes_left} minutes left
              </p>
              <p className="bench-big">
                <Src k="closing">
                  <span className={rests ? "mint" : "ball"}>{rests ? "Rest the starters" : "Keep the starters in"}</span>
                </Src>
              </p>
              <div className="stats bench-stats">
                <div className="stat">
                  <small>Win chance if they rest</small>
                  <strong className="num">
                    <Src k="closing">{pct(moment.rest[at]!, 1)}</Src>
                  </strong>
                  <small>{lost < 0.05 ? "the same as if they play" : `${lost.toFixed(1)} points less than if they play`}</small>
                </div>
                <div className="stat">
                  <small>Minutes saved if they rest</small>
                  <strong className="num">up to {Math.round(saved)}</strong>
                  <small>for the 5 starters together</small>
                </div>
              </div>
              <p className="dim">
                Real coaches keep <Src k="closingCoach">{moment.coach[at]!.toFixed(1)}</Src> of their 5 starters on court here.
                {!rests && lead > 0 && ahead !== null && ` Rest them when you are ahead by ${ahead}.`}
                {!rests && lead < 0 && behind !== null && ` Rest them when you are behind by ${behind}.`}
              </p>
            </div>
            <div className="bench-sliders">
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
                <span>Lead over {oppCity}</span>
                <input type="range" min={-most} max={most} value={lead} aria-valuetext={place(lead)} onChange={(e) => setLead(Number(e.target.value))} />
                <b className="num">{lead > 0 ? `+${lead}` : lead}</b>
              </label>
            </div>
          </>
        )}
        <div>
          <div className="bench-if">
            <span className="dim">Risk</span>
            <Segmented small label="Risk you accept" value={risk} onChange={setRisk} options={RISKS} />
          </div>
          <p className="dim help" style={{ fontSize: 13 }}>
            {RISK_NOTE[risk]} It gives up at most {(p.price * 1000).toFixed(1)} points of win chance for 10 minutes saved. If the lead shrinks, bring them back.
          </p>
        </div>
        {decided.length > 0 && (
          <div className="strip closing-past">
            <p style={{ fontSize: 14 }}>
              <b>
                In <Src k="closingProof">{decided.length}</Src> of your {p.past.length} games the app would say rest.
              </b>{" "}
              Your starters played about <Src k="closingProof">{Math.round(after / decided.length)}</Src> more minutes in each, the 5 added together.{" "}
              {turned > 0 && `The result changed in ${turned}.`}
            </p>
            <label className="closing-pick">
              <span className="dim">See it in a real game</span>
              <select className="select" value={pastId} onChange={(e) => setPastId(e.target.value)}>
                <option value="">Choose a game</option>
                {[...decided].reverse().filter((g) => g.starter_minutes_after > 0).map((g) => (
                  <option key={g.game_id} value={g.game_id}>
                    {label(g.game_id)}, {g.won ? "won" : "lost"} by {Math.abs(g.leads[g.leads.length - 1]!)}: {g.starter_minutes_after} min
                  </option>
                ))}
              </select>
            </label>
          </div>
        )}
        <p className="strip dim" style={{ fontSize: 13 }}>
          <b>Can I trust it?</b> In {p.season} the app said rest <Src k="closingProof">{p.proof.team_games.toLocaleString("en")}</Src> times, and the result changed after it{" "}
          <Src k="closingProof">{p.proof.turned === 1 ? "once" : `${p.proof.turned} times`}</Src>. It does not see fouls or injuries.
        </p>
      </section>
    </div>
  );
}
