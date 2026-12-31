import { needTitle } from "./PlanMatchup";
import { useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { getClosing, getGamePlayers, getGameRead, postAbsences, postPlanWinChance, postSubstitutions, type ClosingPlan, type GamePlayer, type GamePlayers, type GameRead, type PlanRequest, type PlanScore, type SubstitutionsResult } from "../api";
import { TeamLogo } from "../components/Media";
import { SheetFrame } from "../components/Frame";
import { Await, Empty } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { useRoster } from "../hooks/useRoster";
import { shortNames, longDay, pct, playWords, POSITION } from "../lib/format";
import { benchChanges, clockText } from "../lib/subs";
import { draftOf, useReplay, type PlanDraft } from "../state/replay";
import { changesOf, playerName } from "./planText";

// The same test as in Plan.tsx: the plan holds every choice of the coach.
const sameRequest = (d: PlanDraft, r: PlanRequest) =>
  JSON.stringify([d.locks, d.profile, d.max_rotation, d.caps]) === JSON.stringify([r.locks, r.profile, r.max_rotation, r.caps]);

const LIKELY = 0.75; // the limits of Home: a higher chance to play is not a doubt
const REGULAR = 10; // minutes per game: under this, a player in doubt is no news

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
      <Await r={read} what="the game plan" slowNote="The app compares 5 plans." frame={<SheetFrame />}>
        {(r) => (
          <Await r={roster} what="your players" frame={<SheetFrame />}>
            {(ours) => <Await r={theirs} what="their players" frame={<SheetFrame />}>{(them) => <Sheet gameId={gameId} oppId={oppId} read={r} roster={ours} theirs={them} />}</Await>}
          </Await>
        )}
      </Await>
    </div>
  );
}


function Sheet({ gameId, oppId, read, roster, theirs }: { gameId: string; oppId: string; read: GameRead; roster: GamePlayers; theirs: GamePlayers }) {
  const { team, nextGame, opponent, gamePlan, setPlanOf } = useReplay();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);
  // The plan that the coach has on screen, or the recommended one before he opens the Game plan.
  const chosen = gamePlan?.gameId === gameId ? gamePlan.tried[gamePlan.current] : undefined;
  const score: PlanScore = chosen?.score ?? read.options[0]!.score;
  const { request, result, win_probability: win } = score;
  const key = JSON.stringify(request);
  const subs = useResource(() => postSubstitutions(team.id, gameId, request), [team.id, gameId, key]);
  const closing = useResource(() => getClosing(team.id, gameId, "careful"), [team.id, gameId]);
  const absences = useResource(() => postAbsences(team.id, gameId, request), [team.id, gameId, key]);
  const name = useMemo(() => {
    const names = shortNames(roster.players);
    return (id: string) => names.get(id) ?? id;
  }, [roster]);
  const their = shortNames(theirs.players);
  const opp = opponent(oppId);
  const plan = result.plan;
  if (!plan || !nextGame)
    return (
      <Empty title="There is no plan to print" action={<Link className="btn" to="/plan?tab=rotation">Change the rotation</Link>}>
        {result.lock_error ?? "The players left cannot fill the game."}
      </Empty>
    );
  // A change of the coach that the plan does not hold yet, so this page cannot show it.
  const waiting = gamePlan?.gameId === gameId && !sameRequest(gamePlan.draft, request) ? changesOf(gamePlan.draft, request, playerName(roster), (id) => roster.players.some((p) => p.player_id === id && p.joined)) : [];
  const updatePlan = async () => {
    if (gamePlan?.gameId !== gameId) return;
    const { locks, profile, max_rotation, caps, pairs } = gamePlan.draft;
    setBusy(true);
    setFailed(null);
    try {
      const next = await postPlanWinChance(team.id, gameId, { locks, profile, max_rotation, caps });
      const summary = changesOf(next.request, gamePlan.tried[0]!.score.request, playerName(roster), () => false).join(", ");
      const number = gamePlan.tried.filter((t) => t.own && t.label.startsWith("Your plan")).length + 1;
      setPlanOf(team.id, gameId, (s) => ({ ...s, draft: draftOf(next, pairs), tried: [...s.tried, { label: `Your plan ${number}`, summary, score: next, pairs, own: true }], current: s.tried.length }));
    } catch (e) {
      setFailed(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  const starters = plan.starters.map((s) => s.player_id);
  const minutes = new Map(plan.minutes.map((m) => [m.player_id, m.minutes]));
  const bench = plan.minutes.filter((m) => !starters.includes(m.player_id)).sort((a, b) => b.minutes - a.minutes);
  const planned = new Set(plan.minutes.map((m) => m.player_id));
  // In doubt: the same rule as Home. A player whom the coach takes out is out, and one with a small chance is in doubt, not out.
  const locked = (p: GamePlayer) => request.locks[p.player_id] === "out";
  const doubt = (p: GamePlayer) => playWords(p) !== null && p.play_chance! < LIKELY && (p.availability === 0 || (p.minutes ?? 0) >= REGULAR); // with a chance to play, nobody is plainly out
  const doubtOurs = roster.players.filter((p) => !locked(p) && doubt(p));
  const doubtTheirs = theirs.players.filter(doubt);
  const outOurs = roster.players.filter((p) => locked(p) || (p.availability === 0 && !planned.has(p.player_id) && !doubt(p)));
  const outTheirs = theirs.players.filter((p) => p.availability === 0 && !doubt(p));
  // The reason counts a player under 60% as missing. This page gives his chance, so it must not say that he "will not play".
  const sure = (text: string) => ([...doubtOurs, ...doubtTheirs].some((p) => text.includes(p.name)) ? text.replace("will not play", "may not play") : text);
  const chance = (id: string) => {
    const p = doubtOurs.find((x) => x.player_id === id);
    return p ? playWords(p) : null;
  };
  const watch = theirs.players
    .filter((p) => p.availability > 0 && p.prediction)
    .sort((a, b) => b.prediction!.points - a.prediction!.points)
    .slice(0, 3);

  return (
    <>
      <section className="answer no-print">
        <div>
          <h1>
            Game sheet: {team.name} {nextGame.home ? "vs" : "at"} {opp.name}
          </h1>
          <p className="sub">1 page for the bench, with the plan you have now. Change the plan and this page follows.</p>
        </div>
        <div className="aside">
          <Link className="btn" to="/plan">
            Change the plan
          </Link>
          <button className={waiting.length ? "btn" : "btn primary"} onClick={() => window.print()}>
            Print or save as PDF
          </button>
        </div>
      </section>
      {waiting.length > 0 && (
        <div className="sheet-waiting no-print" role="status">
          <p>
            <b>Not in this sheet yet:</b> {failed ?? waiting.join(", ")}
          </p>
          <button className="btn small primary" disabled={busy} onClick={() => void updatePlan()}>
            {busy ? "Updating" : "Update the plan"}
          </button>
        </div>
      )}
      <article className="sheet" aria-label="Game sheet">
        <header className="sheet-top">
          <TeamLogo id={team.id} size={40} paper />
          <div>
            <h2>
              {team.city} {team.name} {nextGame.home ? "vs" : "at"} {opp.city} {opp.name}
            </h2>
            <p>
              {longDay(nextGame.date)}
              {nextGame.tip ? `, ${nextGame.tip} US Eastern` : ""}, {nextGame.home ? "home" : "away"}
            </p>
          </div>
          <TeamLogo id={oppId} size={40} paper />
          <p className="sheet-win">
            <b>{win === null ? "n/a" : pct(win)}</b>
            to win with {chosen?.own ? "your plan" : "the plan of the app"}
          </p>
        </header>
        <div className="sheet-grid">
          <Box title="Starting five">
            <ol className="sheet-list">
              {plan.starters.map((s) => (
                <li key={s.player_id}>
                  <b>{name(s.player_id)}</b>
                  <span>
                    {POSITION[s.slot.charAt(0)] ?? s.slot}
                    {chance(s.player_id) && <em>{chance(s.player_id)}</em>}
                  </span>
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
                  <span>{chance(m.player_id) && <em>{chance(m.player_id)}</em>}</span>
                  <span className="num">{m.minutes} min</span>
                </li>
              ))}
            </ol>
          </Box>
          <Box title="What to know about this game">
            {read.reasons.length ? (
              <ul className="sheet-notes">
                {read.reasons.slice(0, 3).map((r) => (
                  <li key={r.title}>
                    <b>{needTitle(r, read.team_line)}.</b> {needTitle(r, read.team_line) === r.title ? sure(r.detail) : ""}
                  </li>
                ))}
              </ul>
            ) : (
              <p>No clear edge for either team. Play your normal game.</p>
            )}
            <p>
              <b>Watch:</b> {watch.map((p) => `${their.get(p.player_id) ?? p.name} (about ${Math.round(p.prediction!.points)} points)`).join(", ")}
            </p>
          </Box>
          <Box title="Out or in doubt">
            <p>
              <b>{team.city} out:</b> {outOurs.length ? outOurs.map((p) => name(p.player_id)).join(", ") : "nobody"}
            </p>
            {doubtOurs.length > 0 && (
              <p>
                <b>{team.city} in doubt:</b> {doubtOurs.map((p) => `${name(p.player_id)} (${playWords(p)})`).join(", ")}
              </p>
            )}
            <p>
              <b>{opp.city} out:</b> {outTheirs.length ? outTheirs.map((p) => their.get(p.player_id) ?? p.name).join(", ") : "nobody"}
            </p>
            {doubtTheirs.length > 0 && (
              <p>
                <b>{opp.city} in doubt:</b> {doubtTheirs.map((p) => `${their.get(p.player_id) ?? p.name} (${playWords(p)})`).join(", ")}
              </p>
            )}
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
                    .filter((p) => (minutes.get(p.player_id) ?? 0) >= 20)
                    .sort((a, b) => (minutes.get(b.player_id) ?? 0) - (minutes.get(a.player_id) ?? 0))
                    .slice(0, 6)
                    .map((p) => (
                      <li key={p.player_id}>
                        <b>No {name(p.player_id)}:</b>{" "}
                        {p.win_chance === null
                          ? "the others cannot fill the game."
                          : `${p.new_starters.length ? `start ${p.new_starters.map(name).join(" and ")}` : "keep the other starters"}${gained(p.gains.map((g) => g.player_id), p.new_starters, planned, name)}.`}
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

// Who gets the minutes of a missing player: of the 2 who gain most, the ones who do not start now. Players from outside the plan come apart.
function gained(ids: string[], starting: string[], planned: Set<string>, name: (id: string) => string): string {
  const first = ids.slice(0, 2).filter((id) => !starting.includes(id));
  const more = first.filter((id) => planned.has(id)).map(name);
  const enter = first.filter((id) => !planned.has(id)).map(name);
  return `${more.length ? `, more minutes for ${more.join(" and ")}` : ""}${enter.length ? `, and ${enter.join(" and ")} ${enter.length > 1 ? "come" : "comes"} into the rotation` : ""}`;
}

function Box({ title, wide, children }: { title: string; wide?: boolean; children: ReactNode }) {
  return (
    <section className={wide ? "sheet-box full" : "sheet-box"}>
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
          {q === 4 && (
            <p>
              <b>Finish with:</b> {lineups[lineups.length - 1]!.map(name).join(", ")}
            </p>
          )}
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
