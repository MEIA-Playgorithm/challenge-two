import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { getCloseGames, getEvaluation, getModels, getWinModel, type CloseGames, type Evaluation, type ModelVersion, type WinModelVersion } from "../api";
import { TrustCards } from "../components/Frame";
import { Await, Empty, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { pct, season } from "../lib/format";
import { compareErrors } from "../lib/models";

// The page in 1 minute: can the coach trust the app? Every number comes from the tests of the active models and
// from the plans of real games. Page: Models (Can I trust it?).
export function ModelOverview() {
  const models = useResource(getModels, []);
  const evaluation = useResource(getEvaluation, []);
  const close = useResource(getCloseGames, []).data;
  const methods = useResource(getWinModel, []); // the score of the team rating alone. The page works without it
  const find = (name: string) => models.data?.find((m) => m.name === name);
  const result = find("game_result");
  // The leakage tests of every active model that the app uses.
  const checks = [result, find("player_performance")].flatMap((m) => m?.evidence.flatMap((e) => e.leakage) ?? []);
  const passed = checks.filter((l) => l.passed).length;
  return (
    <>
      <section className="answer">
        <div>
          <h1>As a second opinion, yes. The last word is yours.</h1>
          {result && (
            <p className="sub keep">
              It learned from {season(result.first_season)} to {season(result.validation_season - 1)}. We tested it on {result.rows.test.toLocaleString("en")} games of {season(result.test_season)} that it had never seen.{" "}
              {checks.length > 0 && (
                <Link to="/models?model=game_result&view=checks">
                  {passed === checks.length ? `All ${checks.length} checks against looking into the future pass` : `${passed} of ${checks.length} checks against looking into the future pass`}
                </Link>
              )}
            </p>
          )}
        </div>
      </section>
      <div className="trust-overview fill">
        <Await r={models} what="the tests of the predictions" frame={<TrustCards n={3} />}>
          {() => (
            <>
              <Winner m={result} methods={methods.data} />
              <Chance m={result} />
              <Points m={find("player_performance")} e={evaluation.data} />
            </>
          )}
        </Await>
        <Await r={evaluation} what="the tests of the plans" frame={<TrustCards n={1} />}>
          {(e) => <Plan e={e} close={close} />}
        </Await>
        <Unknown late={evaluation.data?.plans.find((p) => !p.same_players)?.absent_share} />
      </div>
    </>
  );
}

type BarRow = { name: string; value: number; text: string; ours?: boolean };

function Card({ question, answer, value, unit, bars, max, children, to, link }: { question: string; answer: string; value: ReactNode; unit: string; bars: BarRow[]; max: number; children: ReactNode; to: string; link: string }) {
  return (
    <section className="board trust-card">
      <p className="trust-question">{question}</p>
      <h2>{answer}</h2>
      <p className="trust-value">
        <strong>{value}</strong> <span>{unit}</span>
      </p>
      <ul className="trust-bars">
        {bars.map((b) => (
          <li key={b.name} className={b.ours ? "ours" : undefined}>
            <span>{b.name}</span>
            <b className="num">{b.text}</b>
            <i aria-hidden="true">
              <i style={{ width: `${Math.min(100, (b.value / max) * 100)}%` }} />
            </i>
          </li>
        ))}
      </ul>
      <p className="trust-text">{children}</p>
      <Link to={to}>{link}</Link>
    </section>
  );
}

const Missing = ({ question }: { question: string }) => (
  <section className="board trust-card">
    <p className="trust-question">{question}</p>
    <Empty title="Not tested yet">Train the models to see this answer.</Empty>
  </section>
);

const outcomeOf = (m: ModelVersion | undefined) => m?.evidence.find((e) => e.outcome)?.outcome;

function Winner({ m, methods }: { m: ModelVersion | undefined; methods: WinModelVersion | null }) {
  const question = "Does it pick the winner?";
  const outcome = outcomeOf(m);
  if (!m || !outcome) return <Missing question={question} />;
  const [[awayRight, homeWrong], [awayWrong, homeRight]] = outcome.confusion;
  const games = awayRight + homeWrong + awayWrong + homeRight;
  const right = (awayRight + homeRight) / games;
  const home = (awayWrong + homeRight) / games; // the simple rule: the home team always wins
  const forward = m.evidence.find((e) => e.outcome)?.forward;
  // The stronger simple rule, only when it was scored on the same games.
  const same = methods?.test_season === m.test_season && methods.rows.test === games;
  const rating = same ? methods.evidence[0]?.classification.baselines.test.elo?.accuracy : undefined;
  return (
    <Card
      question={question}
      answer={right > home ? `Yes, about ${Math.round(right * 10)} times in 10` : "Not better than a simple rule"}
      value={<Src k="metrics">{pct(right)}</Src>}
      unit="of the winners were right"
      max={1}
      bars={[
        { name: "The app", value: right, text: pct(right), ours: true },
        ...(rating ? [{ name: "Pick the higher rated team", value: rating, text: pct(rating) }] : []),
        { name: "Always pick the home team", value: home, text: pct(home) },
      ]}
      to="/models?model=game_result"
      link="See the test of the winners"
    >
      {forward && forward.winner_right !== null && `In ${season(forward.season)}, so far: ${pct(forward.winner_right)} of ${forward.rows} games.`}
    </Card>
  );
}

// The games in which the app gave the home team 60% to 80%: did it win that often?
function Chance({ m }: { m: ModelVersion | undefined }) {
  const question = "Is a 70% chance really 70%?";
  const bins = outcomeOf(m)?.calibration.bins.filter((b) => b.predicted >= 0.6 && b.predicted < 0.8) ?? [];
  const games = bins.reduce((sum, b) => sum + b.n, 0);
  if (!games) return <Missing question={question} />;
  const said = bins.reduce((sum, b) => sum + b.predicted * b.n, 0) / games;
  const won = bins.reduce((sum, b) => sum + b.observed * b.n, 0) / games;
  const gap = won - said;
  return (
    <Card
      question={question}
      answer={Math.abs(gap) <= 0.05 ? "Yes, close to it" : gap > 0 ? "It wins more often than that" : "No, it wins less often"}
      value={<Src k="metrics">{pct(won)}</Src>}
      unit={`won, when the app said ${pct(said)}`}
      max={1}
      bars={[
        { name: "What the app said", value: said, text: pct(said) },
        { name: "What happened", value: won, text: pct(won), ours: true },
      ]}
      to="/models?model=game_result"
      link="See every level of chance"
    >
      From the {games} games where it gave the home team 60% to 80%.
    </Card>
  );
}

function Points({ m, e }: { m: ModelVersion | undefined; e: Evaluation | null }) {
  const question = "How far off are a player's points?";
  const evidence = m?.evidence.find((x) => x.target === "points");
  const error = m?.test.mae_points;
  const simple = evidence?.baselines.reduce((a, b) => (b.mae < a.mae ? b : a));
  if (!m || error === undefined || !simple) return <Missing question={question} />;
  const range = e?.ranges.find((r) => r.target === "points" && r.season === m.test_season);
  const verdict = compareErrors(error, simple.mae);
  return (
    <Card
      question={question}
      answer={verdict === "same" ? "Like a simple average" : verdict === "better" ? "Closer than a simple average" : "A simple average is closer"}
      value={<Src k="metrics">{error.toFixed(1)}</Src>}
      unit="points off on average"
      max={Math.max(error, simple.mae)}
      bars={[
        { name: "The app", value: error, text: error.toFixed(1), ours: true },
        { name: simple.name === "Last 10 games" ? "His last 10 games" : "The past average", value: simple.mae, text: simple.mae.toFixed(1) },
      ]}
      to="/models?model=player_performance"
      link="See the test of the players"
    >
      {range && `So trust the range more than the number: the real points were inside it ${pct(range.coverage)} of the time.`}
    </Card>
  );
}

function Plan({ e, close }: { e: Evaluation; close: CloseGames | null }) {
  const question = "Does the plan beat a real coach?";
  const coach = (same: boolean) => e.plans.find((p) => p.same_players === same)?.comparisons.find((c) => c.name === "real_minutes");
  // The close games are the fair test: in a decided game the coach rests his best players.
  const near = close?.groups.find((g) => g.name === "within 5 points");
  const fair = near ? { difference: near.gain, ahead: near.ahead } : coach(true);
  const early = coach(false);
  const games = near?.games ?? e.plans.find((p) => p.same_players)?.games;
  if (!fair || !games) return <Missing question={question} />;
  const { low, high } = fair.difference;
  const clear = low > 0 || high < 0;
  return (
    <Card
      question={question}
      answer={low > 0 ? (early && early.difference.high < 0 ? "Only with all the news" : "It did a little better in our test") : high < 0 ? "No, the coach did better" : "No clear difference"}
      value={<Src k="evaluation">{pct(fair.ahead)}</Src>}
      unit={`ahead in ${games} real ${near ? "close " : ""}games`}
      max={1}
      bars={[
        { name: "The plan ahead", value: fair.ahead, text: pct(fair.ahead), ours: true },
        { name: "The coach ahead or level", value: 1 - fair.ahead, text: pct(1 - fair.ahead) },
      ]}
      to="/models?model=decisions"
      link="See the test of the plans"
    >
      More points, rebounds and assists from the same players.{clear ? "" : " The gap could be luck."}
      {early && early.difference.high < 0 && " With only the news of the day before, it lost clearly."}
    </Card>
  );
}

// What the data does not hold, and what the coach can do about it.
function Unknown({ late }: { late: number | undefined }) {
  const items = [
    { name: "Defence", text: "It sees steals, blocks and the score while a player is on court, not who can guard their star.", action: "Set your stopper to Starts in the plan." },
    { name: "Chemistry", text: "It rates players one by one, not who plays well together.", action: "Keep the groups that work for you." },
    { name: "Fouls", text: "It plans the minutes as if nobody gets into foul trouble.", action: "Have a substitute ready for each starter." },
    {
      name: "Late absences",
      text: `It reads the injury report of the day before.${late ? ` In our test, ${pct(late)} of the planned minutes went to players who then did not play.` : ""}`,
      action: "Set him Out and plan again.",
    },
  ];
  return (
    <section className="board trust-unknown" aria-labelledby="trust-unknown-h">
      <header>
        <h2 id="trust-unknown-h">What the app does not know</h2>
        <span className="note">You do. This is where your eyes beat the numbers.</span>
      </header>
      <ul>
        {items.map((i) => (
          <li key={i.name}>
            <h3>{i.name}</h3>
            <p>{i.text}</p>
            <p className="trust-action">{i.action}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
