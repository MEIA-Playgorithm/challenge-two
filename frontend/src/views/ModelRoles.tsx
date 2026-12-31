import { getPlayerRoles, type SeasonGame } from "../api";
import { Scatter } from "../components/charts";
import { HeadAndCards } from "../components/Frame";
import { Await, Empty, Src } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, lastName } from "../lib/format";
import { useReplay } from "../state/replay";

// The colour and the table symbol of each role. Scatter draws the shapes in this order.
const FIXED_COLORS: Record<string, string> = {
  Creator: "var(--mint)",
  "Scoring wing": "var(--ball)",
  Connector: "var(--dim)",
  "Interior big": "var(--amber)",
};
const FIXED_SYMBOLS: Record<string, string> = { Creator: "●", "Scoring wing": "■", Connector: "▲", "Interior big": "◆" };
const LEARNED_COLORS: Record<string, string> = { Creator: "var(--mint)", "Interior big": "var(--amber)", "Outside shooter": "var(--dim)" };
const LEARNED_SYMBOLS: Record<string, string> = { Creator: "●", "Interior big": "■", "Outside shooter": "▲" };

// The roles of the players of both teams of the next game. Page: Models (Player roles).
export function ModelRoles() {
  const { nextGame } = useReplay();
  if (!nextGame) return <Empty title="No game left">Choose an earlier day to see the roles of a game.</Empty>;
  return <Roles key={nextGame.game_id} game={nextGame} />;
}

function Roles({ game }: { game: SeasonGame }) {
  const { team, opponent } = useReplay();
  const opp = opponent(game.opponent_id);
  const r = useResource(() => getPlayerRoles(team.id, game.game_id), [team.id]);
  return (
    <Await r={r} what="player roles" frame={<HeadAndCards action={false} />} isEmpty={(d) => d.players.length === 0}>
      {(d) => (
        <>
          <section className="answer">
            <div>
              <h1>Each player gets 1 of {d.roles.length} roles, from {d.learned ? "how he played in his earlier games" : "what we expect him to do on court"}.</h1>
              <p className="sub">
                Next game, {game.home ? "vs" : "at"} {opp.city} on {day(game.date)}. The names are {team.city}. The points without a name are {opp.name}: put the mouse on one to see who he is.
              </p>
            </div>
          </section>
          <div className="roles-grid fill">
            <section className="board">
              <Scatter
                points={d.players.map((p) => ({ x: p.x, y: p.y, label: p.name, short: p.own_team ? lastName(p.name) : "", group: p.role }))}
                label="Player roles on two axes"
                xLabel="more scoring and passing"
                yLabel={d.learned ? "more play near the basket" : "more rebounding, less passing"}
                colors={d.learned ? LEARNED_COLORS : FIXED_COLORS}
              />
            </section>
            <section className="board">
              <header>
                <h2>The typical player of each role</h2>
                <span className="note">
                  <Src k="stats">per 36 minutes</Src>
                </span>
              </header>
              <table className="table">
                <thead>
                  <tr>
                    <th>Role</th>
                    <th className="r">Points</th>
                    <th className="r">Rebounds</th>
                    <th className="r">Assists</th>
                  </tr>
                </thead>
                <tbody>
                  {d.roles.map((role) => (
                    <tr key={role.role}>
                      <td>
                        <span aria-hidden="true" style={{ color: (d.learned ? LEARNED_COLORS : FIXED_COLORS)[role.role] }}>
                          {(d.learned ? LEARNED_SYMBOLS : FIXED_SYMBOLS)[role.role]}
                        </span>{" "}
                        {role.role}
                      </td>
                      <td className="r num">{role.centre.points_per_36.toFixed(1)}</td>
                      <td className="r num">{role.centre.rebounds_per_36.toFixed(1)}</td>
                      <td className="r num">{role.centre.assists_per_36.toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="faint" style={{ fontSize: 13, marginTop: 10 }}>
                {d.learned ? (
                  <>
                    The app learned these roles from real games: it puts together the players who shoot, pass, rebound and defend alike. A role describes how a player plays. It does not say how good he is, and no plan uses
                    it. Many players are between 2 roles. The chart shows the players with 8 or more predicted minutes, and 200 or more minutes in this season and the last one.
                  </>
                ) : (
                  <>
                    Fixed rules on the predictions for 36 minutes, not a model. The first rule that fits wins: Creator, 5.5 assists or more. Interior big, 9.5 rebounds or more, or a center. Scoring wing, 19 points or
                    more. Connector, everybody else. The chart shows the players with 8 or more predicted minutes.
                  </>
                )}
              </p>
            </section>
          </div>
        </>
      )}
    </Await>
  );
}
