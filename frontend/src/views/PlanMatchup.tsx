import { Link } from "react-router-dom";
import type { GameRead, Stat } from "../api";
import { TeamLogo } from "../components/Media";
import { Src, Term } from "../components/ui";
import { lastName, pct, signed } from "../lib/format";
import { useReplay } from "../state/replay";

export const NEED_LABEL: Record<Stat, string> = { points: "scoring", rebounds: "rebounding", assists: "passing" };

export function Reasons({ read }: { read: GameRead }) {
  return (
    <>
      {read.reasons.length ? (
        <ul style={{ margin: 0, paddingLeft: 16, display: "grid", gap: 4, lineHeight: 1.3 }}>
          {read.reasons.map((x) => (
            <li key={x.title}>
              <Src k="needs">
                <b>{x.title}</b>
              </Src>{" "}
              <span className="badge info">more {NEED_LABEL[x.need]}</span>
              <div className="dim" style={{ fontSize: 14 }}>
                {x.detail}
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="dim">No clear matchup edge in the predictions, so every stat counts the same.</p>
      )}
      <div className="weights inline" style={{ marginTop: 8 }} aria-label="Matchup weights">
        {(["points", "rebounds", "assists"] as const).map((k) => (
          <div key={k}>
            <span style={{ textTransform: "capitalize" }}>{k}</span>
            <span className="track">
              <span style={{ width: `${read.priorities.weights[k] * 100}%` }} />
            </span>
            <span className="num r">
              <Src k="ahp">{read.priorities.weights[k].toFixed(2)}</Src>
            </span>
          </div>
        ))}
      </div>
      <p className="faint" style={{ fontSize: 13, marginTop: 4, lineHeight: 1.3 }}>
        Each need sets the <Term k="ahp">AHP</Term> pair judgments, AHP turns them into the weights. <Term k="cr">Consistency ratio</Term>{" "}
        <Src k="ahp">{read.priorities.cr.toFixed(3)}</Src>.
      </p>
    </>
  );
}

// The scouting report: what the ML models predict, and what that means for the plan.
// The win chance bar is in the side panel, and all the reasons with their bars are on the Predictions page.
export function PlanMatchup({ read, oppId, oppCity, home }: { read: GameRead; oppId: string; oppCity: string; home: boolean }) {
  const { team: mine } = useReplay();
  const line = read.team_line;
  const side = (teamId: string, city: string, atHome: boolean) => (
    <span className="with-media">
      <TeamLogo id={teamId} size={28} />
      <b>{city}</b>
      <span className="faint">{atHome ? "Home" : "Away"}</span>
    </span>
  );
  const row = (teamId: string, team: string, l: { points: number; rebounds: number; assists: number }) => (
    <tr>
      <td>
        <span className="with-media">
          <TeamLogo id={teamId} size={20} />
          {team}
        </span>
      </td>
      <td className="r num">{l.points.toFixed(1)}</td>
      <td className="r num">{l.rebounds.toFixed(1)}</td>
      <td className="r num">{l.assists.toFixed(1)}</td>
    </tr>
  );
  return (
    <div className="hub-matchup">
      <section className="board" aria-labelledby="pred-h">
        <header>
          <h2 id="pred-h">Scouting report</h2>
          <Link to="/predict" className="note">
            All reasons in Predictions
          </Link>
        </header>
        <div className="faceoff" aria-label={`${mine.city} ${home ? "hosts" : "visits"} ${oppCity}`}>
          {side(mine.id, mine.city, home)}
          <span className="dim">{home ? "vs" : "at"}</span>
          {side(oppId, oppCity, !home)}
        </div>
        <p style={{ margin: "6px 0 10px" }}>
          <Term k="winChance">Game result model</Term>, before any plan:{" "}
          <Src k="win">
            <b className="mint num">{pct(read.win.win_probability)}</b>
          </Src>{" "}
          for {mine.city}.
        </p>
        <div className="scouting">
          <p className="dim">
            <Src k="teamLine">Expected team line</Src>, per 240 minutes
          </p>
          <table className="table">
            <thead>
              <tr>
                <th />
                <th className="r">Points</th>
                <th className="r">Rebounds</th>
                <th className="r">Assists</th>
              </tr>
            </thead>
            <tbody>
              {row(mine.id, mine.city, line.us)}
              {row(oppId, oppCity, line.them)}
            </tbody>
          </table>
          <p className="faint" style={{ fontSize: 13 }}>
            The win chance does not come from this line. The game model reads the margins of both teams, the rest, the home court and who can play in the usual rotations.
          </p>
          <p style={{ margin: "8px 0" }}>
            <Term k="plays">Chance to play</Term>: <Src k="availability">{read.availability.likely} players</Src> will play.
            {read.availability.out.length > 0 && <span className="dim"> Not playing: {read.availability.out.map(lastName).join(", ")}.</span>}
          </p>
          <p className="dim">Largest pushes on the predicted margin, in points</p>
          <ul className="drivers">
            {[...read.win.drivers]
              .sort((a, b) => Math.abs(b.points) - Math.abs(a.points))
              .slice(0, 3)
              .map((d) => (
                <li key={d.label}>
                  <span>{d.label}</span>
                  <Src k="win" extra="This is one input's push on the predicted margin, in points.">
                    <span className={`num ${d.points >= 0 ? "mint" : "ball"}`}>
                      {d.points >= 0 ? "▲" : "▼"} {signed(d.points, 1)}
                    </span>
                  </Src>
                </li>
              ))}
          </ul>
        </div>
      </section>
      <section className="board" aria-labelledby="needs-h">
        <header>
          <h2 id="needs-h">What this game needs</h2>
          <span className="note">
            <Term k="plntdia">Feeds the planner</Term>
          </span>
        </header>
        <Reasons read={read} />
      </section>
    </div>
  );
}
