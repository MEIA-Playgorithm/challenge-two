import { Link } from "react-router-dom";
import { getGamePlayers, type GamePlayers, type GameRead } from "../api";
import { TeamLogo } from "../components/Media";
import { Src, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { lastName, pct, signed } from "../lib/format";
import { useReplay } from "../state/replay";
import { driverText, NEED_ACTION, nameList, restText, STAT_WORD, verdict } from "./planText";

// The needs of the game in plain words: what they do better, and what to do about it.
export function Needs({ read }: { read: GameRead }) {
  if (!read.reasons.length) return <p className="dim">No clear edge for either team. Play your normal game: the recommended plan counts every stat the same.</p>;
  return (
    <ul className="plan-needs">
      {read.reasons.map((r) => (
        <li key={r.title}>
          <h3>
            <Src k="needs">{r.title}</Src>
          </h3>
          <p className="dim">{r.detail}</p>
          <p className="plan-do">
            <span aria-hidden="true">→</span> {NEED_ACTION[r.need]}
          </p>
        </li>
      ))}
    </ul>
  );
}

// The weights that the needs give to the recommended plan.
export function SuggestedMix({ read }: { read: GameRead }) {
  return (
    <div className="weights" aria-label="How much each stat counts in the recommended plan">
      {(["points", "rebounds", "assists"] as const).map((k) => (
        <div key={k}>
          <span className="plan-cap">{STAT_WORD[k]}</span>
          <span className="track">
            <span style={{ width: `${read.priorities.weights[k] * 100}%` }} />
          </span>
          <span className="num r">
            <Src k="ahp">{pct(read.priorities.weights[k])}</Src>
          </span>
        </div>
      ))}
    </div>
  );
}

const REGULAR = 15; // recent minutes per game from which a player gets his own mention

// Who is missing in 1 team: the regulars with their minutes, then the others.
function Absent({ roster }: { roster: GamePlayers }) {
  const byMinutes = [...roster.players].sort((a, b) => (b.minutes ?? 0) - (a.minutes ?? 0));
  const out = byMinutes.filter((p) => p.availability === 0);
  const regulars = out.filter((p) => (p.minutes ?? 0) >= REGULAR);
  const others = out.filter((p) => (p.minutes ?? 0) < REGULAR);
  const doubts = byMinutes.filter((p) => p.status === "Questionable" && p.availability > 0);
  return (
    <>
      <p>
        <Src k="availability">
          <b>{regulars.length ? nameList(regulars.map((p) => `${lastName(p.name)} (${(p.minutes ?? 0).toFixed(0)} min)`)) : "No regular player is out"}</b>
        </Src>
      </p>
      {others.length > 0 && (
        <p className="faint">
          {regulars.length ? "Also" : "Out"}: {others.map((p) => lastName(p.name)).join(", ")}
        </p>
      )}
      {doubts.length > 0 && <p className="ball">Not certain: {doubts.map((p) => lastName(p.name)).join(", ")}</p>}
    </>
  );
}

// The scouting report: why the team is favourite or not, who is out on both sides, and what to work on.
// All the reasons with their bars are on the Predictions page.
export function PlanMatchup({ gameId, read, roster, oppId, oppCity, home }: { gameId: string; read: GameRead; roster: GamePlayers; oppId: string; oppCity: string; home: boolean }) {
  const { team } = useReplay();
  const theirs = useResource(() => getGamePlayers(oppId, gameId), [oppId, gameId]);
  const { win, team_line: line } = read;
  const side = verdict(win.win_probability);
  const reasons = [...win.drivers.map((d) => ({ key: d.feature, text: driverText(d, team.city, oppCity, home), points: d.points })), { key: "rest", text: restText(win), points: win.intercept }]
    .filter((r) => Math.abs(r.points) >= 0.05)
    .sort((a, b) => Math.abs(b.points) - Math.abs(a.points));
  const row = (label: string, a: number, b: number) => (
    <tr>
      <td>{label}</td>
      <td className="r num">{a.toFixed(0)}</td>
      <td className="r num">{b.toFixed(0)}</td>
    </tr>
  );
  return (
    <div className="hub-matchup">
      <section className="board" aria-labelledby="pred-h">
        <header>
          <h2 id="pred-h">{side === "close" ? "Why it is close" : `Why ${side === "favourite" ? team.city : oppCity} is the favourite`}</h2>
          <Link to="/predict" className="note">
            See the full prediction
          </Link>
        </header>
        <p className="faint plan-small">Points that each reason gives {team.city} (+) or takes away (-)</p>
        <ul className="drivers plan-drivers">
          {reasons.map((r) => (
            <li key={r.key}>
              <span>{r.text}</span>
              <Src k="win">
                <span className={`num ${r.points >= 0 ? "mint" : "ball"}`}>
                  {signed(r.points)} <span className="sr-only">points for {team.city}</span>
                </span>
              </Src>
            </li>
          ))}
        </ul>
        <p className="plan-sum">
          Together:{" "}
          <b>
            {Math.abs(win.margin) < 0.5 ? "a level game" : `${win.margin > 0 ? team.city : oppCity} by about ${Math.abs(win.margin).toFixed(0)} ${Math.abs(win.margin) < 1.5 ? "point" : "points"}`}
          </b>
          . <span className="dim">Results often land {win.sigma.toFixed(0)} points above or below, so nothing is decided.</span>
        </p>
        <h3 className="plan-h3">
          <Term k="plays">Who is out</Term> <span className="faint plan-small">(usual minutes)</span>
        </h3>
        <div className="plan-out">
          <div>
            <span className="with-media">
              <TeamLogo id={team.id} size={22} />
              {team.city}
            </span>
            <Absent roster={roster} />
          </div>
          <div>
            <span className="with-media">
              <TeamLogo id={oppId} size={22} />
              {oppCity}
            </span>
            {theirs.data ? (
              <Absent roster={theirs.data} />
            ) : theirs.status === "error" ? (
              <p className="dim">
                Could not load their players.{" "}
                <button className="linklike" onClick={theirs.retry}>
                  Try again
                </button>
              </p>
            ) : (
              <p className="dim" role="status">
                Loading their players.
              </p>
            )}
          </div>
        </div>
      </section>
      <section className="board" aria-labelledby="needs-h">
        <header>
          <h2 id="needs-h">What to work on</h2>
        </header>
        <Needs read={read} />
        {read.reasons.length > 0 && read.options[0]?.score.result.plan && <p className="faint plan-small">The recommended plan already follows this.</p>}
        <h3 className="plan-h3">
          <Src k="teamLine">What we expect from each team</Src>
        </h3>
        <table className="table plan-duel">
          <thead>
            <tr>
              <th>
                <span className="sr-only">Stat</span>
              </th>
              <th className="r">{team.city}</th>
              <th className="r">{oppCity}</th>
            </tr>
          </thead>
          <tbody>
            {row("Points", line.us.points, line.them.points)}
            {row("Rebounds", line.us.rebounds, line.them.rebounds)}
            {row("Assists", line.us.assists, line.them.assists)}
          </tbody>
        </table>
      </section>
    </div>
  );
}
