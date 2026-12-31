import { Link } from "react-router-dom";
import { getGamePlayers, getModels, type GamePlayer, type GamePlayers, type GameRead, type PlanScore } from "../api";
import { FaceOff } from "../components/FaceOff";
import { Faces } from "../components/Faces";
import { TeamLogo } from "../components/Media";
import { WhyBars } from "../components/WhyBars";
import { Bones } from "../components/Bones";
import { Src, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { faceOff, valueWeight } from "../lib/faceoff";
import { pct } from "../lib/format";
import { planInWords, shortOfPlayers, withChoices } from "../lib/plans";
import { useReplay } from "../state/replay";
import { marginWords, reasonsOf } from "../lib/reasons";
import { NEED_ACTION, verdict } from "./planText";

// The title of a need. The rebounds can be the same on the screen: then the reason is the number of centres.
export function needTitle({ need, title, detail }: GameRead["reasons"][number], line: GameRead["team_line"]): string {
  if (need !== "rebounds" || Math.round(line.us.rebounds) !== Math.round(line.them.rebounds)) return title;
  const [, theirs, ours] = /Centres who can play: (\d+) for them, (\d+) for us/.exec(detail) ?? [];
  return theirs && ours && Number(theirs) > Number(ours) ? `They have more centres: ${theirs} against ${ours}` : "The rebounds are close";
}

// The needs of the game in plain words: 1 thing to do for each need, and why.
export function Needs({ read, players }: { read: GameRead; players: GamePlayer[] }) {
  // The reason counts a player with a small chance as missing. He may still play, so it must not say that he will not.
  const mayPlay = players.filter((p) => p.availability === 0 && p.status !== "Out" && (p.play_chance ?? 0) >= 0.1);
  const sure = (text: string) => (mayPlay.some((p) => text.includes(p.name)) ? text.replace("will not play", "may not play") : text);
  if (!read.reasons.length) return <p className="dim">No clear edge for either team. Play your normal game: the recommended plan counts every stat the same.</p>;
  const top = read.reasons.slice(0, 2);
  return (
    <ul className="plan-needs">
      {[...new Set(top.map((r) => r.need))].map((need) => {
        const why = top.filter((r) => r.need === need);
        return (
          <li key={need}>
            <h3>{NEED_ACTION[need]}</h3>
            <p className="dim">
              <Src k="needs">{why.map((r) => needTitle(r, read.team_line)).join(". ")}</Src>.
            </p>
            {why.map((r) => (
              <p className="dim help" key={r.title}>
                {sure(r.detail)}
              </p>
            ))}
          </li>
        );
      })}
    </ul>
  );
}

// Who is missing or in doubt in 1 team.
function Absent({ roster }: { roster: GamePlayers }) {
  return (
    <>
      <Faces players={roster.players} minutes size={52} first={3} />
    </>
  );
}

// 1 stat of both teams, as 2 bars that start in the middle.
function Duel({ label, a, b }: { label: string; a: number; b: number }) {
  const top = Math.max(a, b);
  const gap = Math.round(a) - Math.round(b); // the colour follows the numbers on the screen
  return (
    <li>
      <b className={`num ${gap > 0 ? "us" : ""}`}>{a.toFixed(0)}</b>
      <span className="duel-bar us" aria-hidden="true">
        <i style={{ width: `${(a / top) * 100}%` }} />
      </span>
      <span>{label}</span>
      <span className="duel-bar" aria-hidden="true">
        <i style={{ width: `${(b / top) * 100}%` }} />
      </span>
      <b className={`num ${gap < 0 ? "them" : ""}`}>{b.toFixed(0)}</b>
    </li>
  );
}

// The scouting report: why the team is favourite or not, who is out on both sides, and what to work on.
// All the reasons with their bars are on the Predictions page.
export function PlanMatchup({ gameId, score, planLabel, read, roster, oppId, oppCity }: { gameId: string; score: PlanScore; planLabel: string; read: GameRead; roster: GamePlayers; oppId: string; oppCity: string }) {
  const { team } = useReplay();
  const theirs = useResource(() => getGamePlayers(oppId, gameId), [oppId, gameId]);
  const models = useResource(getModels, []);
  const { win, team_line: line } = read;
  const weight = models.data ? valueWeight(models.data, win) : null;
  const ours = withChoices(roster.players, score.request.locks); // a player set Out does not count here
  const sides = theirs.data && weight !== null ? faceOff(ours, theirs.data.players, weight) : null;
  const margin = win.margin + (score.margin_change ?? 0); // with the plan on the screen
  const planned = score.win_probability;
  const side = verdict(planned ?? win.win_probability);
  const reasons = reasonsOf(win, team.city, oppCity).filter((r) => Math.abs(r.points) >= 0.05);
  return (
    <div className="hub-matchup">
      <section className="board" aria-labelledby="pred-h">
        <header>
          <h2 id="pred-h">{side === "close" ? "Why it is close" : `Why ${side === "favourite" ? team.city : oppCity} is the favourite`}</h2>
          <Link to="/predict" className="note">
            See the full prediction
          </Link>
        </header>
        <p className="faint plan-small">Points that each reason gives to the team next to them</p>
        <WhyBars reasons={reasons} us={team.city} them={oppCity} usId={team.id} themId={oppId} />
        {planned !== null && pct(planned) !== pct(win.win_probability) && (
          <p className="dim plan-note">
            {Object.keys(score.request.locks).length ? "These reasons do not count your choices" : "These reasons are for the usual minutes"} ({pct(win.win_probability)} to win). With {planInWords(planLabel)}: <b>{pct(planned)}</b>.{shortOfPlayers(score, win.win_probability) && " Short of players: nobody may play more than 36 minutes."}
          </p>
        )}
        <p className="plan-sum">
          Expected:{" "}
          <b>
            {Math.abs(margin) < 0.5 ? "a level game" : `${margin > 0 ? team.city : oppCity} by about ${Math.abs(margin).toFixed(0)} ${Math.abs(margin) < 1.5 ? "point" : "points"}`}
          </b>
          <br />
          <span className="dim plan-range">
            From {marginWords(margin - win.sigma)} to {marginWords(margin + win.sigma)} is normal.
          </span>
        </p>
        <h2 className="plan-work">What to work on</h2>
        <Needs read={read} players={[...roster.players, ...(theirs.data?.players ?? [])]} />
        {read.reasons.length > 0 && read.options[0]?.score.result.plan && <p className="faint plan-small">The recommended plan already follows this.</p>}
        <h3 className="plan-h3">
          <Src k="teamLine">Expected tonight</Src>
        </h3>
        <ul className="duel">
          <Duel label="Rebounds" a={line.us.rebounds} b={line.them.rebounds} />
          <Duel label="Assists" a={line.us.assists} b={line.them.assists} />
        </ul>
      </section>
      <section className="board" aria-labelledby="who-h">
        <header>
          <h2 id="who-h">Who makes the difference</h2>
          <span className="fo-unit">Points that each player adds</span>
        </header>
        {sides ? (
          <FaceOff sides={sides} us={team.city} them={oppCity} usId={team.id} themId={oppId} />
        ) : theirs.data && models.data ? (
          <p className="dim">Too few players can play to compare the teams.</p>
        ) : theirs.status === "error" || models.status === "error" ? null : (
          <Bones kind="faces" n={5} />
        )}
        <h3 className="plan-h3">
          <Term k="plays">Out or in doubt</Term> <span className="faint help">(usual minutes)</span>
        </h3>
        <div className="plan-out">
          <div className="out-row">
            <span className="with-media">
              <TeamLogo id={team.id} size={22} />
              {team.city}
            </span>
            <Absent roster={{ ...roster, players: ours }} />
          </div>
          <div className="out-row theirs">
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
              <>
                <p className="sr-only" role="status" aria-busy="true">
                  Loading their players.
                </p>
                <Bones kind="faces" n={4} />
              </>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
