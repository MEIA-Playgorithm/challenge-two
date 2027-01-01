import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { getExpectedWins, getGamePlayers, getRoster, type GamePlayer, type RosterPlayer, type SeasonGame } from "../api";
import { Histogram, SeasonRibbon } from "../components/charts";
import { Await, Empty, Src, Tabs, Term, WinLoss } from "../components/ui";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { useResource } from "../hooks/useResource";
import { addDaysIso, day, f1, gameCount, lastName, nameList, pct, playWords } from "../lib/format";
import { DayChange, useDayChange } from "../components/DayChange";
import { shortReason, timesInTen } from "../lib/reasons";
import { useReplay } from "../state/replay";
import { SeasonErrors } from "./SeasonErrors";

const TABS = [
  { id: "results", label: "Results" },
  { id: "roster", label: "Roster" },
  { id: "errors", label: "Was the app right?" },
  { id: "wins", label: "How many wins?" },
] as const;
type Tab = (typeof TABS)[number]["id"];

export function SeasonView() {
  const [params, setParams] = useSearchParams();
  const tab = (TABS.find((t) => t.id === params.get("tab"))?.id ?? "results") as Tab;
  const { team, played, games, nextGame, opponent, season } = useReplay();
  const past = games.slice(0, played);
  const wins = past.filter((g) => g.team_score > g.opponent_score).length;
  const last10 = past.slice(-10);
  const w10 = last10.filter((g) => g.team_score > g.opponent_score).length;
  const before = nextGame?.date ?? addDaysIso(games[games.length - 1]?.date ?? "2026-04-13", 1);

  return (
    <div className="page">
      <section className="answer">
        <div>
          <h1>
            {played === 0 ? (
              `${team.city} has not played yet.`
            ) : nextGame ? (
              <>
                {team.city} is <b className="num">{wins}-{played - wins}</b> after {gameCount(played)}.
              </>
            ) : (
              <>
                {team.city} finished <b className="num">{wins}-{played - wins}</b>.
              </>
            )}
          </h1>
          <p className="sub">
            {played ? `Last ${last10.length}: ${w10}-${last10.length - w10}. ` : "No game played yet. "}
            {nextGame ? `Next: ${nextGame.home ? "against" : "at"} ${opponent(nextGame.opponent_id).city} ${opponent(nextGame.opponent_id).name}, ${day(nextGame.date)}.` : "The season is over."}
          </p>
        </div>
        {nextGame && (
          <div className="aside">
            <Link className="btn" to="/plan">
              Plan the {opponent(nextGame.opponent_id).name} game
            </Link>
          </div>
        )}
      </section>

      <section className="board fill">
        <Tabs id="season" label="Season views" value={tab} onChange={(id) => setParams((p) => (p.set("tab", id), p))} tabs={TABS.filter((t) => (nextGame || t.id !== "wins") && (played > 0 || t.id !== "errors")).map((t) => [t.id, t.label] as const)} />
        <div role="tabpanel" id="season-panel" aria-labelledby={`season-tab-${tab}`}>
          {tab === "results" && (
            <Await r={season} what="the season" isEmpty={(d) => d.games.length === 0} empty={<Empty title="No games in this season">The schedule is empty for this team.</Empty>}>
              {() => <Results />}
            </Await>
          )}
          {tab === "roster" && <Roster before={before} />}
          {tab === "errors" && <SeasonErrors played={played} />}
          {tab === "wins" && (nextGame ? <Wins key={nextGame.game_id} gameId={nextGame.game_id} /> : <Empty title="No games left">The season is over on the day you chose. Choose an earlier day to look ahead.</Empty>)}
        </div>
      </section>
    </div>
  );
}

// The numbers of wins that almost never happen only make the chart smaller. The target always stays on it.
function shown(all: { wins: number; simulated: number }[], target: number | null) {
  const seen = all.filter((x) => x.simulated >= 0.001).map((x) => x.wins);
  const low = Math.min(...seen, target ?? Infinity);
  const high = Math.max(...seen, target ?? -Infinity);
  return all.filter((x) => x.wins >= low && x.wins <= high).map((x) => ({ x: x.wins, y: x.simulated }));
}

const LIST = 6; // the games in one list, so that two lists fit without a scroll

function Results() {
  const { games, played, opponent } = useReplay();
  const { asked, ask, cancel } = useDayChange();
  const navigate = useNavigate();
  const size = played ? LIST : 2 * LIST; // no chart before the first game, so there is room
  const recent = games.slice(Math.max(0, played - 2 * size), played).reverse();
  const upcoming = games.slice(played, played + 2 * size);
  // Before the first game and after the last one, the two lists hold the same kind of games.
  const over = upcoming.length === 0;
  return (
    <>
      {played > 0 && (
        <>
          <SeasonRibbon games={games} played={played} abbr={(id) => opponent(id).abbr} onPick={(n) => (n > played ? ask(n - 1) : navigate(`/season/game/${games[n - 1]!.game_id}`))} />
          <div className="legend" style={{ margin: "4px 0 8px" }}>
            <span>
              <i className="swatch" style={{ background: "var(--us)" }} /> Win
            </span>
            <span>
              <i className="swatch" style={{ background: "var(--loss)" }} /> Loss
            </span>
            <span className="faint">A taller bar is a bigger margin, cut at 25 points. Press a bar to look back at the game.</span>
          </div>
        </>
      )}
      <DayChange asked={asked} cancel={cancel} />
      <div className="grid-2 results-lists">
        {played > 0 && <Played title="Last games" games={recent.slice(0, LIST)} />}
        {over && recent.length > LIST && <Played title="Before that" games={recent.slice(LIST)} />}
        {!over && <Upcoming title={played ? "Coming up" : "First games"} games={upcoming.slice(0, size)} />}
        {!played && upcoming.length > size && <Upcoming title="After that" games={upcoming.slice(size)} />}
      </div>
    </>
  );
}

function ListTitle({ children }: { children: string }) {
  return (
    <h2 className="dim" style={{ fontSize: 14, fontWeight: 500, margin: "8px 0 6px" }}>
      {children}
    </h2>
  );
}

function Opponent({ game }: { game: SeasonGame }) {
  const { opponent } = useReplay();
  const them = opponent(game.opponent_id);
  return (
    <span className="with-media">
      {game.home ? "vs" : "at"} <TeamLogo id={game.opponent_id} /> {them.city} {them.name}
    </span>
  );
}

function Played({ title, games }: { title: string; games: SeasonGame[] }) {
  return (
    <div>
      <ListTitle>{title}</ListTitle>
      <table className="table">
        <tbody>
          {games.map((g) => (
            <tr key={g.game_id}>
              <td className="num dim">{day(g.date, false).replace(" ", "\u00a0")}</td>
              <td>
                <Opponent game={g} />
              </td>
              <td>
                <WinLoss won={g.team_score > g.opponent_score} />
              </td>
              <td className="r num score-link">
                <Link to={`/season/game/${g.game_id}`} aria-label={`${g.team_score}-${g.opponent_score}, look back at this game`}>
                  {g.team_score}-{g.opponent_score}
                </Link>
                {g.overtime && <span className="dim"> OT</span>}
              </td>
              <td className="r back-link">
                <Link to={`/season/game/${g.game_id}`} aria-label={`Look back at the game of ${day(g.date)}`}>
                  Look back
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Upcoming({ title, games }: { title: string; games: SeasonGame[] }) {
  return (
    <div>
      <ListTitle>{title}</ListTitle>
      <table className="table">
        <tbody>
          {games.map((g) => (
            <tr key={g.game_id}>
              <td className="num dim">{day(g.date, false).replace(" ", "\u00a0")}</td>
              <td>
                <Opponent game={g} />
              </td>
              <td className="r"><span className="faint">{g.tip ? `${g.tip} ET` : ""}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const REGULAR = 10; // minutes per game: the line above the table names only these players

const isOut = (p: GamePlayer) => p.availability === 0;
const inDoubt = (p: GamePlayer) => !isOut(p) && (p.play_chance != null ? p.play_chance < 0.75 : !!p.status && p.status !== "Available");

function Roster({ before }: { before: string }) {
  const { team, nextGame, opponent } = useReplay();
  const gameId = nextGame?.game_id ?? null;
  const r = useResource(async () => {
    const [roster, next] = await Promise.all([getRoster(team.id, before), gameId ? getGamePlayers(team.id, gameId) : null]);
    return { roster: roster.players, next: next?.players ?? [] };
  }, [team.id, before, gameId]);
  return (
    <Await r={r} what="the roster" isEmpty={(d) => d.roster.length + d.next.length === 0} empty={<Empty title="Nobody has played yet">The roster fills in after the first game.</Empty>}>
      {(d) => {
        const status = new Map(d.next.map((p) => [p.player_id, p] as const));
        const known = new Set(d.roster.map((p) => p.player_id));
        const rows: { id: string; name: string; position: string | null; line: RosterPlayer | null }[] = [
          ...d.roster.map((p) => ({ id: p.player_id, name: p.name, position: p.position, line: p })),
          ...d.next.filter((p) => !known.has(p.player_id)).map((p) => ({ id: p.player_id, name: p.name, position: p.position, line: null })),
        ];
        const regulars = d.next.filter((p) => (p.minutes ?? 0) >= REGULAR).sort((a, b) => (b.minutes ?? 0) - (a.minutes ?? 0));
        const names = (list: GamePlayer[]) => nameList(list.map((p) => lastName(p.name)));
        const out = regulars.filter(isOut);
        const doubt = regulars.filter(inDoubt);
        const played = d.roster.length > 0;
        return (
          <>
            <p className="roster-news">
              {nextGame && out.length + doubt.length === 0 && <>No regular player is out or in doubt for the {opponent(nextGame.opponent_id).name} game.</>}
              {out.length > 0 && (
                <>
                  Not expected to play: <b>{names(out)}</b>.{" "}
                </>
              )}
              {doubt.length > 0 && (
                <>
                  In doubt: <b>{names(doubt)}</b>.{" "}
                </>
              )}
              {played && <span className="faint">Numbers are averages per game.</span>}
            </p>
            <div className="scroll" tabIndex={0} role="region" aria-label="Roster">
              <table className="table fold">
                <thead>
                  <tr>
                    <th>Player</th>
                    {nextGame && <th>{nextGame.home ? "Against" : "At"} {opponent(nextGame.opponent_id).name}</th>}
                    <th>Position</th>
                    {played && (
                      <>
                        <th className="r">Games</th>
                        <th className="r">Starts</th>
                        <th className="r">Minutes</th>
                        <th className="r">Points</th>
                        <th className="r">Rebounds</th>
                        <th className="r">Assists</th>
                      </>
                    )}
                  </tr>
                </thead>
                <tbody>
                  {rows.map(({ id, name, position, line }) => (
                    <tr key={id}>
                      <td className="name">
                        <span className="with-media">
                          <PlayerAvatar id={id} size={26} />
                          <Link to={`/season/player/${id}`}>{name}</Link>
                        </span>
                      </td>
                      {nextGame && (
                        <td className="roster-status">
                          <CanPlay p={status.get(id)} />
                        </td>
                      )}
                      <td className="wide-only" data-label="Position">{position ?? ""}</td>
                      {played && (
                        <>
                          <td className="r num" data-label="Games">{line?.games ?? 0}</td>
                          <td className="r num wide-only" data-label="Starts">{line?.starts ?? 0}</td>
                          <td className="r num" data-label="Min">{line ? f1(line.minutes) : "-"}</td>
                          <td className="r num" data-label="Pts">{line ? f1(line.points) : "-"}</td>
                          <td className="r num" data-label="Reb">{line ? f1(line.rebounds) : "-"}</td>
                          <td className="r num" data-label="Ast">{line ? f1(line.assists) : "-"}</td>
                        </>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        );
      }}
    </Await>
  );
}

// Can he play the next game? The same words as "Out or in doubt" on Home.
function CanPlay({ p }: { p: GamePlayer | undefined }) {
  if (!p) return <span className="faint">Not in the squad</span>;
  if (!isOut(p) && !inDoubt(p)) return <span className="faint wide-only">Can play</span>;
  return (
    <>
      <span className={`badge ${isOut(p) ? "bad" : "warn"}`}>{playWords(p) ?? (isOut(p) ? "Out" : p.status)}</span> <small className="dim">{p.status_reason ? shortReason(p.status_reason) : p.missed_games ? `Missed the last ${p.missed_games === 1 ? "game" : `${p.missed_games >= 10 ? "10 or more" : p.missed_games} games`}` : ""}</small>
    </>
  );
}

function Wins({ gameId }: { gameId: string }) {
  const { team } = useReplay();
  const [target, setTarget] = useState<number | null>(null); // null until the first answer gives the expected wins
  const r = useResource(() => getExpectedWins(team.id, gameId, target), [team.id, gameId, target]);
  useEffect(() => {
    if (target === null && r.data) setTarget(Math.round(r.data.simulated_mean));
  }, [target, r.data]);
  return (
    <Await r={r} what="the rest of the season" slowNote="The app plays the rest of the season 10,000 times. The first time takes about 15 seconds or more, then it is quick.">
      {(d) => (
        <div className="wins-grid fill">
          <div style={{ display: "grid", gap: 14, alignContent: "start" }}>
            <p className="office-lead">
              {team.city} should finish with about{" "}
              <Src k="sim">
                <b className="us">{d.simulated_mean.toFixed(0)} wins</b>
              </Src>
              .
            </p>
            <p className="dim">
              {d.wins_so_far} won, {gameCount(d.games_left)} left. The app <Term k="simulation">plays them {d.simulations.toLocaleString("en")} times</Term>: 9 times in 10, the season ends with {d.interval.low} to{" "}
              {d.interval.high} wins.
            </p>
            {target !== null && (
              <div className="board sunk">
                <label className="field">
                  <span className="office-question">
                    How many wins do you want? <b className="num">{target}</b>
                  </span>
                  <input type="range" min={d.wins_so_far} max={d.wins_so_far + d.games_left} value={target} onChange={(e) => setTarget(Number(e.target.value))} aria-valuetext={`${target} wins`} />
                </label>
                {d.target_probability !== null && (
                  <p style={{ marginTop: 8 }} aria-busy={r.status === "loading"}>
                    {target <= d.wins_so_far ? (
                      `${team.city} already has ${d.wins_so_far} wins.`
                    ) : (
                      <>
                        {team.city} gets at least {target} wins {timesInTen(d.target_probability)} (<Src k="sim">{pct(d.target_probability)}</Src>).{" "}
                      </>
                    )}
                    {target > d.wins_so_far && (
                      <span className="dim">
                        That takes {target - d.wins_so_far} wins in the last {gameCount(d.games_left)}.
                      </span>
                    )}
                  </p>
                )}
              </div>
            )}
            <p className="faint office-small">Uses only what is known before the next game. Later injuries and trades can change it.</p>
          </div>
          <div>
            <Histogram
              bars={shown(d.distribution ?? [], target)}
              marks={target === null ? [] : [{ x: target, label: `you want ${target}` }]}
              highlightFrom={target}
              label={`How often each number of wins happens, about ${d.simulated_mean.toFixed(0)} on average`}
            />
            <div className="legend">
              <span>Wins at the end of the season. A taller bar happens more often.</span>
              <span>
                <i className="swatch" style={{ background: "var(--us)" }} /> Enough wins
              </span>
              <span>
                <i className="swatch" style={{ background: "var(--line-strong)" }} /> Too few
              </span>
            </div>
          </div>
        </div>
      )}
    </Await>
  );
}
