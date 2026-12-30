import { useMemo, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { getClosing, getGamePlayers, getGameRead, postAbsences, postSubstitutions, type ClosingPlan, type GamePlayers, type GameRead, type PlanScore, type SubstitutionsResult } from "../api";
import { TeamLogo } from "../components/Media";
import { Await, Empty } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { useRoster } from "../hooks/useRoster";
import { lastName, longDay, pct, POSITION } from "../lib/format";
import { benchChanges, clockText } from "../lib/subs";
import { useReplay } from "../state/replay";

// The game sheet: 1 page for the bench, with the plan that the coach chose. It prints on 1 A4 page in black on white.
export function SheetView() {
  const { nextGame } = useReplay();
  if (!nextGame)
    return (
      <div className="page">
        <Empty title="No game left to plan" action={<Link className="btn" to="/">Choose another day</Link>}>
          The season is over at this point.
        </Empty>
      </div>
    );
  return <SheetLoader key={nextGame.game_id} gameId={nextGame.game_id} oppId={nextGame.opponent_id} />;
}

function SheetLoader({ gameId, oppId }: { gameId: string; oppId: string }) {
  const { team, gamePlan } = useReplay();
  const read = useResource(() => getGameRead(team.id, gameId), [team.id, gameId]);
  const roster = useRoster(team.id, gameId, gamePlan?.gameId === gameId ? gamePlan.tried.map((t) => t.score.request.locks) : []);
  const theirs = useResource(() => getGamePlayers(oppId, gameId), [oppId, gameId]);
  return (
    <div className="page sheet-page">
      <Await r={read} what="the game plan" slowNote="The app compares 5 plans.">
        {(r) => (
          <Await r={roster} what="your players">
            {(ours) => <Await r={theirs} what="their players">{(them) => <Sheet gameId={gameId} oppId={oppId} read={r} roster={ours} theirs={them} />}</Await>}
          </Await>
        )}
      </Await>
    </div>
  );
}


function Sheet({ gameId, oppId, read, roster, theirs }: { gameId: string; oppId: string; read: GameRead; roster: GamePlayers; theirs: GamePlayers }) {
  const { team, nextGame, opponent, gamePlan } = useReplay();
  // The plan that the coach has on screen, or the recommended one before he opens the Game plan.
  const chosen = gamePlan?.gameId === gameId ? gamePlan.tried[gamePlan.current] : undefined;
  const score: PlanScore = chosen?.score ?? read.options[0]!.score;
  const { request, result, win_probability: win } = score;
  const key = JSON.stringify(request);
  const subs = useResource(() => postSubstitutions(team.id, gameId, request), [team.id, gameId, key]);
  const closing = useResource(() => getClosing(team.id, gameId, "careful"), [team.id, gameId]);
  const absences = useResource(() => postAbsences(team.id, gameId, request), [team.id, gameId, key]);
  const name = useMemo(() => {
    const names = new Map(roster.players.map((p) => [p.player_id, lastName(p.name)]));
    return (id: string) => names.get(id) ?? id;
  }, [roster]);
  const opp = opponent(oppId);
  const plan = result.plan;
  if (!plan || !nextGame)
    return (
      <Empty title="There is no plan to print" action={<Link className="btn" to="/plan?tab=rotation">Change the rotation</Link>}>
        {result.lock_error ?? "The players left cannot fill the game."}
      </Empty>
    );
  const starters = plan.starters.map((s) => s.player_id);
  const minutes = new Map(plan.minutes.map((m) => [m.player_id, m.minutes]));
  const bench = plan.minutes.filter((m) => !starters.includes(m.player_id)).sort((a, b) => b.minutes - a.minutes);
  const planned = new Set(plan.minutes.map((m) => m.player_id));
  const outOurs = roster.players.filter((p) => (p.availability === 0 && !planned.has(p.player_id)) || request.locks[p.player_id] === "out");
  const outTheirs = theirs.players.filter((p) => p.availability === 0);
  const watch = theirs.players
    .filter((p) => p.availability > 0 && p.prediction)
    .sort((a, b) => b.prediction!.points - a.prediction!.points)
    .slice(0, 3);

  return (
    <>
      <section className="answer no-print">
        <div>
          <h1>Your game sheet is ready.</h1>
          <p className="sub">1 page for the bench, with the plan you have now. Change the plan and this page follows.</p>
        </div>
        <div className="aside">
          <Link className="btn" to="/plan">
            Change the plan
          </Link>
          <button className="btn primary" onClick={() => window.print()}>
            Print or save as PDF
          </button>
        </div>
      </section>
      <article className="sheet" aria-label="Game sheet">
        <header className="sheet-top">
          <TeamLogo id={team.id} size={40} />
          <div>
            <h2>
              {team.city} {nextGame.home ? "vs" : "at"} {opp.city} {opp.name}
            </h2>
            <p>
              {longDay(nextGame.date)}
              {nextGame.tip ? `, ${nextGame.tip} US Eastern` : ""}, {nextGame.home ? "home" : "away"}
            </p>
          </div>
          <TeamLogo id={oppId} size={40} />
          <p className="sheet-win">
            <b>{win === null ? "n/a" : pct(win)}</b>
            win chance
          </p>
        </header>
        <div className="sheet-grid">
          <Box title="Starting five">
            <ol className="sheet-list">
              {plan.starters.map((s) => (
                <li key={s.player_id}>
                  <b>{name(s.player_id)}</b>
                  <span>{POSITION[s.slot.charAt(0)] ?? s.slot}</span>
                  <span className="num">{minutes.get(s.player_id)} min</span>
                </li>
              ))}
            </ol>
          </Box>
          <Box title="From the bench">
            <ol className="sheet-list">
              {bench.map((m) => (
                <li key={m.player_id}>
                  <b>{name(m.player_id)}</b>
                  <span />
                  <span className="num">{m.minutes} min</span>
                </li>
              ))}
            </ol>
          </Box>
          <Box title={`What ${opp.city} brings`}>
            {read.reasons.length ? (
              <ul className="sheet-notes">
                {read.reasons.slice(0, 3).map((r) => (
                  <li key={r.title}>
                    <b>{r.title}.</b> {r.detail}
                  </li>
                ))}
              </ul>
            ) : (
              <p>No clear edge for either team. Play your normal game.</p>
            )}
            <p>
              <b>Watch:</b> {watch.map((p) => `${lastName(p.name)} (about ${Math.round(p.prediction!.points)} points)`).join(", ")}
            </p>
          </Box>
          <Box title="Who is out">
            <p>
              <b>{team.city}:</b> {outOurs.length ? outOurs.map((p) => lastName(p.name)).join(", ") : "nobody"}
            </p>
            <p>
              <b>{opp.city}:</b> {outTheirs.length ? outTheirs.map((p) => lastName(p.name)).join(", ") : "nobody"}
            </p>
          </Box>
          <Box title="Substitutions" wide>
            <Await r={subs} what="the substitutions">{(s) => <Changes subs={s} name={name} />}</Await>
          </Box>
          <Box title="Last quarter: rest the starters when">
            <Await r={closing} what="the last quarter">{(c) => <RestTable closing={c} />}</Await>
          </Box>
          <Box title="If a player drops out">
            <Await r={absences} what="the backup plans" slowNote="The app plans the game again without each player.">
              {(a) => (
                <ul className="sheet-notes">
                  {a.plans
                    .filter((p) => starters.includes(p.player_id))
                    .slice(0, 5)
                    .map((p) => (
                      <li key={p.player_id}>
                        <b>No {name(p.player_id)}:</b>{" "}
                        {p.win_chance === null
                          ? "the others cannot fill the game."
                          : `${p.new_starters.length ? `start ${p.new_starters.map(name).join(" and ")}` : "keep the other starters"}, more minutes for ${p.gains
                              .slice(0, 2)
                              .map((g) => name(g.player_id))
                              .join(" and ")}.`}
                      </li>
                    ))}
                </ul>
              )}
            </Await>
          </Box>
        </div>
        <footer>
          Made with what was known the day before the game. The plan is a suggestion: you see things that numbers do not, such as defence, fouls and how a player feels.
        </footer>
      </article>
    </>
  );
}

function Box({ title, wide, children }: { title: string; wide?: boolean; children: ReactNode }) {
  return (
    <section className={wide ? "sheet-box wide" : "sheet-box"}>
      <h3>{title}</h3>
      {children}
    </section>
  );
}

function Changes({ subs, name }: { subs: SubstitutionsResult; name: (id: string) => string }) {
  const lineups = (subs.paths.find((p) => p.context === "balanced") ?? subs.paths[0])?.lineups;
  if (!lineups?.length) return <p>{subs.error ?? subs.lock_error ?? "There is no order for this plan."}</p>;
  const changes = benchChanges(lineups, subs.block_minutes);
  return (
    <div className="sheet-quarters">
      {[1, 2, 3, 4].map((q) => (
        <div key={q}>
          <h4>Quarter {q}</h4>
          <ul>
            {changes
              .filter((c) => c.quarter === q)
              .map((c) => (
                <li key={c.minute}>
                  <b className="num">{clockText(c)}</b>
                  <span>
                    {c.in.length ? `In: ${c.in.map(name).join(", ")}` : "No change"}
                    {c.out.length ? <em>Out: {c.out.map(name).join(", ")}</em> : null}
                  </span>
                </li>
              ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

function RestTable({ closing }: { closing: ClosingPlan }) {
  return (
    <table className="sheet-table">
      <thead>
        <tr>
          <th scope="col">Minutes left</th>
          {closing.moments.map((m) => (
            <th key={m.minutes_left} scope="col" className="num">
              {m.minutes_left}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        <tr>
          <th scope="row">Ahead by</th>
          {closing.moments.map((m) => (
            <td key={m.minutes_left} className="num">
              {m.limits.ahead === null ? "never" : `${m.limits.ahead}+`}
            </td>
          ))}
        </tr>
        <tr>
          <th scope="row">Behind by</th>
          {closing.moments.map((m) => (
            <td key={m.minutes_left} className="num">
              {m.limits.behind === null ? "never" : `${m.limits.behind}+`}
            </td>
          ))}
        </tr>
      </tbody>
    </table>
  );
}
