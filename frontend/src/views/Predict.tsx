import { useState } from "react";
import { Link } from "react-router-dom";
import { getGamePlayers, getWinChance, type GamePlayer, type Range } from "../api";
import { DriverBars, WinBar } from "../components/charts";
import { Await, Bar, Empty, Segmented, Src, StatusBadge, Term } from "../components/ui";
import { PlayerAvatar } from "../components/Media";
import { useResource } from "../hooks/useResource";
import { ALGORITHM_NAME, day, longDay, pct, reportTime } from "../lib/format";
import { useReplay } from "../state/replay";

export function PredictView() {
  const { nextGame, opponent } = useReplay();
  if (!nextGame) {
    return (
      <div className="page">
        <Empty title="No game left to predict" action={<Link className="btn" to="/">Move the replay point</Link>}>
          The replay point is after the last game of the season.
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
            ) : p >= 0.5 ? (
              <>
                {team.city} is{" "}
                <Src k="win">
                  <b>{pct(p)}</b>
                </Src>{" "}
                to beat {opp.city}.
              </>
            ) : (
              <>
                {team.city} is the underdog:{" "}
                <Src k="win">
                  <b>{pct(p)}</b>
                </Src>{" "}
                to beat {opp.city}.
              </>
            )}
          </h1>
          <p className="sub">
            {home ? "Home game" : `Away at ${opp.city}`}, {longDay(date)}
            {tip ? `, ${tip} US Eastern` : ""}. <Term k="cutoff">Injury reports read up to 00:00 US Eastern of {day(date)}</Term>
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
              <div style={{ display: "grid", gap: 10 }}>
                <WinBar p={w.win_probability} us={team.city} them={opp.city} usId={team.id} themId={oppId} />
                <div>
                  {w.drivers?.length > 0 && (
                    <p className="dim" style={{ fontSize: 14, marginBottom: 6 }}>
                      The 5 largest pushes on the predicted margin, in points. Up helps {team.city}.
                    </p>
                  )}
                  <DriverBars drivers={w.drivers} />
                  <p className="faint" style={{ fontSize: 13, marginTop: 6 }}>
                    Predicted margin: <Src k="win">{w.margin >= 0 ? "+" : ""}{w.margin.toFixed(1)}</Src> points, with a typical miss of{" "}
                    {w.sigma.toFixed(1)}. Home edge and other terms: {w.intercept >= 0 ? "+" : ""}
                    {w.intercept.toFixed(1)}.{" "}
                    {ALGORITHM_NAME[w.algorithm]}. The model reads only games before {day(date)}.
                  </p>
                </div>
              </div>
            )}
          </Await>
        </section>

        <section className="board" aria-labelledby="players-h">
          <header>
            <h2 id="players-h">What each player does</h2>
            <span className="note">
              Predicted line with its <Term k="range80">80% range</Term>
            </span>
            <div className="right">
              <Segmented
                label="Team"
                value={side}
                onChange={setSide}
                options={[
                  { value: "us", label: `${team.city}${ours.data ? ` (${ours.data.players.length})` : ""}` },
                  { value: "them", label: `${opp.name}${theirs.data ? ` (${theirs.data.players.length})` : ""}` },
                ]}
              />
            </div>
          </header>
          {side === "us" ? (
            <Await r={ours} what={`${team.city} players`} isEmpty={(d) => d.players.length === 0} empty={<Empty title="No players listed">No player has a recent {team.city} game, and nobody is on the report.</Empty>}>
              {(d) => <PlayerTable players={d.players} tone="mint" />}
            </Await>
          ) : (
            <Await r={theirs} what={`${opp.name} players`} isEmpty={(d) => d.players.length === 0}>
              {(d) => <PlayerTable players={d.players} tone="ball" />}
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

function PlayerTable({ players, tone }: { players: GamePlayer[]; tone: "mint" | "ball" }) {
  return (
    <div className="scroll" tabIndex={0} role="region" aria-label="Player predictions">
      <table className="table fold">
        <thead>
          <tr>
            <th>Player</th>
            <th>
              <Term k="plays">Plays</Term>
            </th>
            <th className="r">
              <Src k="minutes">Minutes</Src>
            </th>
            <th className="r">
              <Src k="stats" extra="Under each value: the 80% range.">Points</Src>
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
          {players.map((p) => (
            <tr key={p.player_id} className={p.availability < 0.1 ? "muted" : undefined}>
              <td>
                <div className="player-cell">
                  <PlayerAvatar id={p.player_id} size={36} />
                  <div>
                    <div className="name">
                      {p.name} <span className="dim" style={{ fontWeight: 400 }}>{p.position}</span>
                    </div>
                    <div className="sub" style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center", marginTop: 2 }}>
                      <StatusBadge status={p.status} availability={p.availability} missed={p.missed_games} />
                      {p.status_reason && <span title={p.status_reason}>{shortReason(p.status_reason)}</span>}
                      {p.prediction?.source === "average" && (
                        <span className="badge warn">
                          <Term k="average">average</Term>
                        </span>
                      )}
                      {!p.status && p.role && <span>{p.role}</span>}
                    </div>
                  </div>
                </div>
              </td>
              <td className="num" data-label="Plays" style={{ whiteSpace: "nowrap" }}>
                <Bar value={p.availability} tone={tone} label={`${pct(p.availability)} to play`} /> <Src k="availability" cell>
                  {pct(p.availability)}
                </Src>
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
                  No earlier game this season, so no prediction. Left out of the plan.
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function shortReason(reason: string) {
  return reason.replace("Injury/Illness - ", "").replace(/;.*$/, "");
}
