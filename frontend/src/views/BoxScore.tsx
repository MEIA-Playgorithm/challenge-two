import { useState } from "react";
import { Link } from "react-router-dom";
import { getBoxScore, getGamePlayers, type BoxScoreLine } from "../api";
import { PlayerAvatar } from "../components/Media";
import { Await, Segmented } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { nameList } from "../lib/format";
import { useReplay } from "../state/replay";

const sum = (rows: BoxScoreLine[], of: (p: BoxScoreLine) => number | undefined) => rows.reduce((total, p) => total + (of(p) ?? 0), 0);
const made = (a: number | undefined, b: number | undefined) => (a === undefined || b === undefined ? "-" : `${a.toFixed(0)}-${b.toFixed(0)}`);
const whole = (x: number | undefined) => (x === undefined ? "-" : x.toFixed(0));
const plus = (x: number | undefined) => (x === undefined ? "-" : `${x > 0 ? "+" : ""}${x.toFixed(0)}`);

type Column = { head: string; name: string; brief: string; of: (p: BoxScoreLine) => string; total: (rows: BoxScoreLine[]) => string };
const one = (head: string, name: string, of: (p: BoxScoreLine) => number | undefined): Column => ({ head, name, brief: name, of: (p) => whole(of(p)), total: (rows) => whole(sum(rows, of)) });
const pair = (head: string, name: string, brief: string, a: (p: BoxScoreLine) => number | undefined, b: (p: BoxScoreLine) => number | undefined): Column => ({
  head,
  name,
  brief,
  of: (p) => made(a(p), b(p)),
  total: (rows) => made(sum(rows, a), sum(rows, b)),
});
const COLUMNS: Column[] = [
  one("REB", "Rebounds", (p) => p.rebounds),
  one("AST", "Assists", (p) => p.assists),
  one("STL", "Steals", (p) => p.steals),
  one("BLK", "Blocks", (p) => p.blocks),
  one("TO", "Turnovers", (p) => p.turnovers),
  pair("FG", "Shots made and taken", "Shots", (p) => p.field_goals_made, (p) => p.field_goals_attempted),
  pair("3PT", "3-point shots made and taken", "3-point", (p) => p.three_pointers_made, (p) => p.three_pointers_attempted),
  pair("FT", "Free throws made and taken", "Free throws", (p) => p.free_throws_made, (p) => p.free_throws_attempted),
];

// The box score of 1 team of a played game, with the points that the app expected as a quiet number.
export function BoxScoreCard({ gameId, oppId }: { gameId: string; oppId: string }) {
  const { team, opponent } = useReplay();
  const [side, setSide] = useState<"us" | "them">("us");
  const id = side === "us" ? team.id : oppId;
  const r = useResource(async () => {
    const [box, roster] = await Promise.all([getBoxScore(id, gameId), getGamePlayers(id, gameId)]);
    const expected = new Map(roster.players.map((p) => [p.player_id, p.prediction?.points ?? null] as const));
    const rows = box.players.filter((p) => p.played).sort((a, b) => b.minutes - a.minutes);
    return { rows, expected, rest: box.players.filter((p) => !p.played).map((p) => p.name) };
  }, [id, gameId]);
  return (
    <section className="board fill box-score" aria-labelledby="box-h">
      <header>
        <h2 id="box-h">Box score</h2>
        <div className="right">
          <Segmented
            small
            label="Team"
            value={side}
            onChange={setSide}
            options={[
              { value: "us", label: team.name },
              { value: "them", label: opponent(oppId).name },
            ]}
          />
        </div>
      </header>
      <Await r={r} what="the box score">
        {({ rows, expected, rest }) => {
          const columns = COLUMNS.filter((c) => rows.some((p) => c.of(p) !== "-")); // a stat that is not in the data has no column
          const net = rows.some((p) => p.plus_minus !== undefined);
          return (
          <>
          <div className="scroll" tabIndex={0} role="region" aria-label="Box score">
            <table className="table fold">
              <thead>
                <tr>
                  <th>Player</th>
                  <th className="r"><abbr title="Minutes">MIN</abbr></th>
                  <th className="r"><abbr title="Points">PTS</abbr></th>
                  <th className="r"><abbr title="Points that the app expected">Expected</abbr></th>
                  {columns.map((c) => (
                    <th key={c.head} className="r"><abbr title={c.name}>{c.head}</abbr></th>
                  ))}
                  {net && <th className="r"><abbr title="Points that the team won or lost by while he was on court">+/-</abbr></th>}
                </tr>
              </thead>
              <tbody>
                {rows.map((p) => {
                  const guess = expected.get(p.player_id);
                  return (
                    <tr key={p.player_id}>
                      <td className="name">
                        <span className="with-media">
                          <PlayerAvatar id={p.player_id} size={26} />
                          {side === "us" ? <Link to={`/season/player/${p.player_id}`}>{p.name}</Link> : p.name}
                        </span>
                      </td>
                      <td className="r num" data-label="Minutes">{Math.round(p.minutes)}</td>
                      <td className="r num" data-label="Points">
                        <b>{whole(p.points)}</b>
                      </td>
                      <td className="r num dim" data-label="Expected">{guess == null ? "-" : guess.toFixed(0)}</td>
                      {columns.map((c) => (
                        <td key={c.head} className="r num" data-label={c.brief}>{c.of(p)}</td>
                      ))}
                      {net && <td className="r num" data-label="Plus-minus">{plus(p.plus_minus)}</td>}
                    </tr>
                  );
                })}
              </tbody>
              <tfoot>
                <tr>
                  <td className="name">Team</td>
                  <td />
                  <td className="r num" data-label="Points">
                    <b>{whole(sum(rows, (p) => p.points))}</b>
                  </td>
                  <td />
                  {columns.map((c) => (
                    <td key={c.head} className="r num" data-label={c.brief}>{rows.some((p) => c.of(p) !== "-") ? c.total(rows) : "-"}</td>
                  ))}
                  {net && <td />}
                </tr>
              </tfoot>
            </table>
          </div>
          {rest.length > 0 && <p className="dim box-rest">Did not play: {nameList(rest)}</p>}
          </>
          );
        }}
      </Await>
    </section>
  );
}
