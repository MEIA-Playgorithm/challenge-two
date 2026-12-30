import { useState } from "react";
import { Link } from "react-router-dom";
import { getGamePlayers, getWinChance, type GamePlayer, type Range } from "../api";
import { WinBar } from "../components/charts";
import { Reasons } from "../components/Reasons";
import { Await, Empty, Segmented, Src, StatusBadge, Term } from "../components/ui";
import { PlayerAvatar } from "../components/Media";
import { useResource } from "../hooks/useResource";
import { day, longDay, reportTime } from "../lib/format";
import { chanceWords, marginWords, shortReason, timesInTen } from "../lib/reasons";
import { useReplay } from "../state/replay";

export function PredictView() {
  const { nextGame, opponent } = useReplay();
  if (!nextGame) {
    return (
      <div className="page">
        <Empty title="No game left to predict" action={<Link className="btn" to="/">Choose an earlier day</Link>}>
          The season is over on the day you chose.
        </Empty>
      </div>
    );
  }
  return <Predict key={nextGame.game_id} gameId={nextGame.game_id} opp={opponent(nextGame.opponent_id)} oppId={nextGame.opponent_id} home={nextGame.home} date={nextGame.date} tip={nextGame.tip} />;
}

function Predict({ gameId, opp, oppId, home, date, tip }: { gameId: string; opp: { city: string; name: string; abbr: string }; oppId: string; home: boolean; date: string; tip: string | null }) {
  const { team } = useReplay();
  const win = useResource(() => getWinChance(team.id, gameId), [team.id, gameId]);
  const ours = useResource(() => getGamePlayers(team.id, gameId), [team.id, gameId]);
  const theirs = useResource(() => getGamePlayers(oppId, gameId), [gameId, oppId]);
  const [side, setSide] = useState<"us" | "them">("us");
  const p = win.data?.win_probability;

  return (
    <div className="page">
      <section className="answer">
        <div>
          <h1>
            {p === undefined ? (
              <>{team.city} against {opp.city}</>
            ) : (
              <>
                {team.city} is <b className={p < 0.5 ? "ball" : undefined}>{chanceWords(p)}</b> against {opp.city}: it wins a game like this {timesInTen(p)}.
              </>
            )}
          </h1>
          <p className="sub">
            {home ? "Home game" : `Away at ${opp.city}`}, {longDay(date)}
            {tip ? `, ${tip} US Eastern` : ""}. <Term k="cutoff">Injury news up to the night before</Term>
            {ours.data?.report_time ? ` (last ${team.city} report: ${reportTime(ours.data.report_time)}).` : "."}
          </p>
        </div>
        <div className="aside">
          <Link className="btn primary" to="/plan">
            Plan this game
          </Link>
        </div>
      </section>

      <div className="predict-grid fill">
        <section className="board" aria-labelledby="who-h">
          <header>
            <h2 id="who-h">Who wins, and why</h2>
          </header>
          <Await r={win} what="the win chance">
            {(w) => (
              <div>
                <WinBar p={w.win_probability} us={team.city} them={opp.city} usId={team.id} themId={oppId} />
                <p className="office-score">
                  Most likely: <Src k="win"><b>{marginWords(w.margin)}</b></Src>
                </p>
                <p className="dim office-small">
                  Basketball is hard to predict. About 2 games in 3 end between {marginWords(w.margin - w.sigma)} and {marginWords(w.margin + w.sigma)}.
                </p>
                <Reasons w={w} us={team.city} them={opp.city} />
                <p className="faint office-small" style={{ marginTop: 10 }}>
                  Points show how much each reason moves the likely score. Reasons under half a point are not shown. The app reads only games before {day(date)}, and
                  not the plan you make.
                </p>
              </div>
            )}
          </Await>
        </section>

        <section className="board" aria-labelledby="players-h">
          <header>
            <h2 id="players-h">What to expect from each player</h2>
            <div className="right">
              <Segmented
                label="Team"
                value={side}
                onChange={setSide}
                options={[
                  { value: "us", label: team.name },
                  { value: "them", label: opp.name },
                ]}
              />
            </div>
          </header>
          <p className="dim office-small" style={{ marginBottom: 6 }}>
            Large number: what the app expects. Small numbers: <Term k="range80">8 games in 10 land in this range</Term>.
          </p>
          {side === "us" ? (
            <Await r={ours} what={`${team.city} players`} isEmpty={(d) => d.players.length === 0} empty={<Empty title="No players listed">No player has a recent {team.city} game, and nobody is on the injury report.</Empty>}>
              {(d) => <PlayerTable players={d.players} linked />}
            </Await>
          ) : (
            <Await r={theirs} what={`${opp.name} players`} isEmpty={(d) => d.players.length === 0}>
              {(d) => <PlayerTable players={d.players} />}
            </Await>
          )}
        </section>
      </div>
    </div>
  );
}

function RangeCell({ label, r, digits = 1, src = "stats" }: { label: string; r: Range | undefined; digits?: number; src?: "stats" | "minutes" }) {
  if (!r) return <td className="r faint" data-label={label}>n/a</td>;
  return (
    <td className="r num" data-label={label}>
      <Src k={src} cell>
        <b style={{ fontWeight: 600 }}>{r.value.toFixed(digits)}</b>
      </Src>
      <div className="sub">
        <Src k="range" cell>
          {r.low.toFixed(0)} to {r.high.toFixed(0)}
        </Src>
      </div>
    </td>
  );
}

// The players who can play, with their numbers, then the players who do not play, with the reason only.
function PlayerTable({ players, linked }: { players: GamePlayer[]; linked?: boolean }) {
  const active = players.filter((p) => p.availability > 0);
  const out = players.filter((p) => p.availability === 0);
  const name = (p: GamePlayer) => (linked ? <Link to={`/season/player/${p.player_id}`}>{p.name}</Link> : p.name);
  return (
    <div className="scroll" tabIndex={0} role="region" aria-label="Player predictions">
      <table className="table fold">
        <thead>
          <tr>
            <th>
              <Term k="plays">Can play ({active.length})</Term>
            </th>
            <th className="r">
              <Src k="minutes">Minutes</Src>
            </th>
            <th className="r">
              <Src k="stats">Points</Src>
            </th>
            <th className="r">
              <Src k="stats">Rebounds</Src>
            </th>
            <th className="r">
              <Src k="stats">Assists</Src>
            </th>
          </tr>
        </thead>
        <tbody>
          {active.map((p) => (
            <tr key={p.player_id}>
              <td>
                <div className="player-cell">
                  <PlayerAvatar id={p.player_id} size={34} />
                  <div>
                    <div className="name">
                      {name(p)} <span className="dim" style={{ fontWeight: 400 }}>{p.position}</span>
                    </div>
                    <div className="sub office-tags">
                      {p.role && <span>{p.role}</span>}
                      {p.status && p.status !== "Available" && <StatusBadge status={p.status} availability={p.availability} missed={p.missed_games} />}
                      {p.status_reason && <span>{shortReason(p.status_reason)}</span>}
                      {p.prediction?.source === "average" && <Term k="average">his recent average</Term>}
                    </div>
                  </div>
                </div>
              </td>
              {p.prediction ? (
                <>
                  <RangeCell label="Min" r={p.minutes_prediction ?? undefined} src="minutes" />
                  <RangeCell label="Pts" r={p.ranges?.points} />
                  <RangeCell label="Reb" r={p.ranges?.rebounds} />
                  <RangeCell label="Ast" r={p.ranges?.assists} />
                </>
              ) : (
                <td colSpan={4} className="dim">
                  No game yet this season, so no prediction.
                </td>
              )}
            </tr>
          ))}
          {out.length > 0 && (
            <tr className="office-split">
              <th colSpan={5} scope="rowgroup">
                Does not play ({out.length})
              </th>
            </tr>
          )}
          {out.map((p) => (
            <tr key={p.player_id}>
              <td>
                <div className="player-cell">
                  <PlayerAvatar id={p.player_id} size={34} />
                  <div className="name">
                    {name(p)} <span className="dim" style={{ fontWeight: 400 }}>{p.position}</span>
                  </div>
                </div>
              </td>
              <td colSpan={4}>
                <div className="office-tags">
                  <StatusBadge status={p.status} availability={p.availability} missed={p.missed_games} />
                  <span className="dim">{p.status_reason ? shortReason(p.status_reason) : "Not on the injury report, but he has not played lately"}</span>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
