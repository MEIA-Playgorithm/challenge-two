import { Link, useSearchParams } from "react-router-dom";
import { MY_TEAM_ID, getBoxScore, getGamePlayers, getGameReview, getWinChance, type GamePlayer, type GameReview } from "../api";
import { Await, Empty, Src, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { day, lastName, longDay, pct, signed } from "../lib/format";
import { useReplay } from "../state/replay";

export function ReviewView() {
  const { games, played, opponent, setPlayed } = useReplay();
  const [params, setParams] = useSearchParams();
  const playedGames = games.slice(0, played);
  const asked = params.get("game");
  const askedIndex = asked ? games.findIndex((g) => g.game_id === asked) : -1;
  const game = asked ? games[askedIndex] : playedGames[playedGames.length - 1];

  if (!playedGames.length) {
    return (
      <div className="page">
        <Empty title="Nothing to review yet" action={<Link className="btn" to="/">Move the replay point</Link>}>
          No game is played at this replay point.
        </Empty>
      </div>
    );
  }
  if (!game) return <div className="page"><Empty title="Unknown game">This game is not in the Boston season.</Empty></div>;
  if (askedIndex >= played) {
    return (
      <div className="page">
        <Empty
          title="This game is after the replay point"
          action={
            <button className="btn primary" onClick={() => setPlayed(askedIndex + 1)}>
              Play up to {day(game.date)}
            </button>
          }
        >
          Its result stays hidden until you move the replay point past it.
        </Empty>
      </div>
    );
  }

  return (
    <div className="page">
      <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
        <label className="field" style={{ gridAutoFlow: "column", alignItems: "center", gap: 10 }}>
          Game
          <select className="select" value={game.game_id} onChange={(e) => setParams({ game: e.target.value })}>
            {[...playedGames].reverse().map((g) => (
              <option key={g.game_id} value={g.game_id}>
                {day(g.date)} {g.home ? "vs" : "at"} {opponent(g.opponent_id).name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <Review key={game.game_id} gameId={game.game_id} />
    </div>
  );
}

function Review({ gameId }: { gameId: string }) {
  const { games, opponent, playedPlan, nextGame } = useReplay();
  const game = games.find((g) => g.game_id === gameId)!;
  const opp = opponent(game.opponent_id);
  const mine = playedPlan?.gameId === gameId && playedPlan.status === "final" ? playedPlan : null;
  const win = useResource(() => getWinChance(MY_TEAM_ID, gameId), [gameId]);
  const players = useResource(() => getGamePlayers(MY_TEAM_ID, gameId), [gameId]);
  const box = useResource(() => getBoxScore(MY_TEAM_ID, gameId), [gameId]);
  const review = useResource(() => getGameReview(MY_TEAM_ID, gameId, mine?.request ?? null), [gameId, mine]);
  const next = nextGame ? opponent(nextGame.opponent_id) : null;
  const won = game.team_score > game.opponent_score;
  const p = win.data?.win_probability;
  const right = p !== undefined && p >= 0.5 === won;

  return (
    <>
      <section className="answer">
        <div>
          <h1>
            {p === undefined ? (
              <>Boston {won ? "won" : "lost"} {game.team_score}-{game.opponent_score}.</>
            ) : (
              <>
                The model gave Boston{" "}
                <Src k="win">
                  <span>{pct(p)}</span>
                </Src>
                . Boston {won ? "won" : "lost"} {game.team_score}-{game.opponent_score}: <b>{right ? "right call" : "wrong call"}</b>.
              </>
            )}
          </h1>
          <p className="sub">
            {game.home ? "vs" : "at"} {opp.city} {opp.name}, {longDay(game.date)}.{" "}
            {game.overtime && (
              <span className="badge warn">
                <Term k="overtime">Overtime</Term>
              </span>
            )}{" "}
            {p !== undefined && (
              <>
                <Term k="logLoss">Log loss</Term> <Src k="errors">{(-(won ? Math.log(p) : Math.log(1 - p))).toFixed(3)}</Src>.
              </>
            )}{" "}
            {mine ? (
              <>
                You played <b>{mine.label}</b>
                {mine.win_probability !== null && (
                  <>
                    {" "}
                    (<Src k="winPlan">{pct(mine.win_probability)}</Src> to win with it)
                  </>
                )}
                .
              </>
            ) : (
              <span className="dim">No plan was played here: the review uses the balanced plan.</span>
            )}
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <Link className="btn small" to={`/game?game=${gameId}`}>
            Watch the replay
          </Link>
          {nextGame && next && (
            <Link className="btn small primary" to="/plan">
              Next game: {nextGame.home ? "vs" : "at"} {next.city}
            </Link>
          )}
        </div>
      </section>

      <div style={{ display: "grid", gridTemplateColumns: "1.45fr 1fr", gap: 16, alignItems: "start" }}>
        <section className="board" aria-labelledby="pred-h">
          <header>
            <h2 id="pred-h">Players: predicted against the box score</h2>
          </header>
          <Await r={players} what="the predictions">
            {(pl) => (
              <Await r={box} what="the box score" isEmpty={(b) => b.players.length === 0}>
                {(b) => <PlayerReview predicted={pl.players} box={b.players} />}
              </Await>
            )}
          </Await>
        </section>
        <section className="board" aria-labelledby="plan-h">
          <header>
            <h2 id="plan-h">{mine ? "Your plan" : "Balanced plan"} against the real coach</h2>
          </header>
          <Await r={review} what="the plan review">
            {(r) => <PlanReview r={r} label={mine?.label ?? "Balanced plan"} names={new Map((players.data?.players ?? []).map((x) => [x.player_id, x.name]))} />}
          </Await>
        </section>
      </div>
    </>
  );
}

function PlayerReview({ predicted, box }: { predicted: GamePlayer[]; box: { player_id: string; name: string; played: boolean; minutes: number; points: number; rebounds: number; assists: number }[] }) {
  const rows = predicted.map((p) => ({ p, real: box.find((b) => b.player_id === p.player_id) }));
  const scored = rows.filter((r) => r.real?.played && r.p.ranges);
  const inside = scored.filter((r) => r.real && r.p.ranges && r.real.points >= r.p.ranges.points.low && r.real.points <= r.p.ranges.points.high).length;
  const callRight = rows.filter((r) => (r.p.availability >= 0.5) === !!r.real?.played).length;
  const playedShare = rows.filter((r) => r.real?.played).length / Math.max(1, rows.length);
  return (
    <>
      <div className="stats" style={{ marginBottom: 12 }}>
        <div className="stat">
          <small>
            Points inside the <Src k="range">80% range</Src>
          </small>
          <strong>
            {inside} of {scored.length}
          </strong>
        </div>
        <div className="stat">
          <small>
            <Src k="availability">Plays or not</Src>, right
          </small>
          <strong>
            {callRight} of {rows.length}
          </strong>
        </div>
        <div className="stat">
          <small>An "always plays" guess</small>
          <strong className="dim">{pct(playedShare)}</strong>
        </div>
      </div>
      <div className="scroll" style={{ maxHeight: "calc(100vh - 360px)", minHeight: 220 }}>
        <table className="table">
          <thead>
            <tr>
              <th>Player</th>
              <th>
                <Src k="availability">Plays</Src>
              </th>
              <th className="r">
                <Src k="minutes" extra="Each cell: real, then predicted.">Minutes</Src>
              </th>
              <th className="r">
                <Src k="stats" extra="Each cell: real, then predicted.">Points</Src>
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
            {rows.map(({ p, real }) => {
              const played = !!real?.played;
              return (
                <tr key={p.player_id} className={!played && p.availability < 0.5 ? "muted" : undefined}>
                  <td className="name">{p.name}</td>
                  <td>
                    <Src k="availability" cell>
                      <span className="num dim">{pct(p.availability)}</span>
                    </Src>{" "}
                    {played ? "played" : "did not play"}{" "}
                    {(p.availability >= 0.5) === played ? <span className="mint">✓</span> : <span className="ball">✗</span>}
                  </td>
                  <Cmp pred={p.minutes_prediction?.value} real={played ? real?.minutes : undefined} />
                  <Cmp pred={p.ranges?.points.value} real={played ? real?.points : undefined} range={p.ranges?.points} />
                  <Cmp pred={p.ranges?.rebounds.value} real={played ? real?.rebounds : undefined} range={p.ranges?.rebounds} />
                  <Cmp pred={p.ranges?.assists.value} real={played ? real?.assists : undefined} range={p.ranges?.assists} />
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="faint" style={{ fontSize: 13, marginTop: 8 }}>
        Each cell: real, then predicted. ✓ the real value fell inside the 80% range, ✗ it did not.
      </p>
    </>
  );
}

function Cmp({ pred, real, range }: { pred?: number; real?: number; range?: { low: number; high: number } }) {
  if (real === undefined)
    return (
      <td className="r faint">
        {pred === undefined ? "" : (
          <Src k={range ? "stats" : "minutes"} cell>
            {pred.toFixed(1)}
          </Src>
        )}
      </td>
    );
  const inside = range ? real >= range.low && real <= range.high : null;
  return (
    <td className="r num">
      <b>{Number.isInteger(real) ? real : real.toFixed(1)}</b>{" "}
      {pred === undefined ? (
        <span className="dim">n/a</span>
      ) : (
        <Src k={range ? "stats" : "minutes"} cell>
          <span className="dim">{pred.toFixed(1)}</span>
        </Src>
      )}{" "}
      {inside === null ? null : inside ? <span className="mint">✓</span> : <span className="ball">✗</span>}
    </td>
  );
}

function PlanReview({ r, names, label }: { r: GameReview; names: Map<string, string>; label: string }) {
  const planMin = new Map(r.plan.plan?.minutes.map((m) => [m.player_id, m.minutes]) ?? []);
  const realMin = new Map(r.real_minutes.map((m) => [m.player_id, m.minutes]));
  const ids = [...new Set([...planMin.keys(), ...realMin.keys()])].sort((a, b) => Math.max(realMin.get(b) ?? 0, planMin.get(b) ?? 0) - Math.max(realMin.get(a) ?? 0, planMin.get(a) ?? 0));
  const realTotal = r.real_minutes.reduce((a, m) => a + m.minutes, 0);
  const max = Math.max(48, ...realMin.values());
  const gap = r.output.plan - r.output.real;
  const profile = typeof r.profile === "string" ? r.profile : "custom";
  return (
    <div style={{ display: "grid", gap: 14 }}>
      <div className="stats">
        <div className="stat">
          <small>{label}, real output</small>
          <strong className="mint">
            <Src k="review" extra="Plan minutes times each player's real output per minute in this game.">
              {r.output.plan.toFixed(1)}
            </Src>
          </strong>
        </div>
        <div className="stat">
          <small>Real coach, real output</small>
          <strong>
            <Src k="review" extra="Real minutes times the same real output, scaled to 240 minutes.">{r.output.real.toFixed(1)}</Src>
          </strong>
        </div>
        <div className="stat">
          <small>Difference</small>
          <strong className={gap >= 0 ? "mint" : "ball"}>
            <Src k="review">{signed(gap)}</Src>
          </strong>
        </div>
      </div>
      <p>
        {gap >= 0
          ? `With what each player really produced tonight, your minutes would have got ${gap.toFixed(1)} more output than the real coach's.`
          : `The real coach's minutes got ${(-gap).toFixed(1)} more output than yours: the players they leaned on had a better night than predicted.`}
      </p>
      <p className="dim" style={{ fontSize: 13 }}>
        Output: points, rebounds and assists over the league rate, weighted by your priorities ({profile === "custom" ? "custom weights" : profile}). The real side is scaled from {realTotal.toFixed(0)} to 240 minutes
        {r.overtime ? " (overtime included)" : ""}. {r.output.guessed_minutes > 0 ? `${r.output.guessed_minutes} plan minutes went to players who did not play; they are shared among the plan's other players the same way. ` : ""}
        On the predicted <Term k="planValue">plan value</Term> the plan scores <Src k="plan">{r.plan_value.toFixed(1)}</Src> and the real minutes {r.real_value.toFixed(1)}: the plan wins that one
        by construction.
      </p>
      <div className="legend">
        <span>
          <i className="swatch" style={{ background: "var(--mint)" }} /> Plan minutes
        </span>
        <span>
          <i className="swatch" style={{ background: "repeating-linear-gradient(135deg, var(--chalk) 0 3px, transparent 3px 5px)" }} /> Real minutes
        </span>
      </div>
      <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 6 }} className="scroll">
        {ids.map((id) => {
          const pm = planMin.get(id) ?? 0;
          const rm = realMin.get(id) ?? 0;
          return (
            <li key={id} style={{ display: "grid", gridTemplateColumns: "92px 1fr 70px", gap: 8, alignItems: "center", fontSize: 13 }}>
              <span className="name">{lastName(names.get(id) ?? id)}</span>
              <span style={{ display: "grid", gap: 2 }} aria-label={`plan ${pm}, real ${rm.toFixed(0)} minutes`} role="img">
                <span style={{ height: 7, width: `${(pm / max) * 100}%`, background: "var(--mint)", borderRadius: 3 }} />
                <span style={{ height: 7, width: `${(rm / max) * 100}%`, background: "repeating-linear-gradient(135deg, var(--chalk) 0 3px, transparent 3px 5px)", borderRadius: 3 }} />
              </span>
              <span className="num r dim">
                {pm} / {rm.toFixed(0)}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
