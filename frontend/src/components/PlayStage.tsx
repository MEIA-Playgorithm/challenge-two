import { useEffect, useRef, useState, type CSSProperties } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getBoxScore, getGamePlayers, getPredictionErrors, getRoster, getWinChance, type SeasonGame } from "../api";
import { useResource } from "../hooks/useResource";
import { day, gameCount, lastName, nameList, pct } from "../lib/format";
import { isWin, marginOf, newsBetween, record, streak, streakWords, stretchOf } from "../lib/stretch";
import { gameColors, teamColor } from "../lib/teams";
import { usePlay, type Play } from "../state/play";
import { planKey, useReplay } from "../state/replay";
import { useGoals } from "./PlayControl";
import { PlayerAvatar, TeamLogo } from "./Media";
import { WinLoss } from "./ui";

// The screen between 2 games: the result of the game that was played, or a run through many games.
export function PlayStage() {
  const { play, close, stop } = usePlay();
  const dialog = useRef<HTMLDialogElement>(null);
  const open = play !== null;
  useEffect(() => {
    if (open && !dialog.current?.open) dialog.current?.showModal();
    if (!open && dialog.current?.open) dialog.current.close();
  }, [open]);
  const running = play?.kind === "run" && play.running;
  return (
    <dialog
      ref={dialog}
      className="stage"
      aria-labelledby="stage-h"
      onCancel={(e) => {
        e.preventDefault();
        if (running) stop();
        else close();
      }}
    >
      {play?.kind === "game" && <GameResult key={play.index} index={play.index} />}
      {play?.kind === "run" && <Run play={play} />}
    </dialog>
  );
}

function Close() {
  const { close } = usePlay();
  return (
    <button className="stage-close" onClick={close} aria-label="Close and go back to the page">
      <svg width="16" height="16" viewBox="0 0 14 14" aria-hidden="true">
        <path d="M3 3l8 8M11 3l-8 8" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      </svg>
    </button>
  );
}

// Said 1 time, at the first Play of this browser.
const TOLD = "playgorithm.told";
function FirstTime() {
  const [first] = useState(() => window.localStorage.getItem(TOLD) === null);
  useEffect(() => window.localStorage.setItem(TOLD, "yes"), []);
  return first ? <p className="stage-note">You are replaying the real 2025-26 season.</p> : null;
}

function GameResult({ index }: { index: number }) {
  const { team, games, opponent } = useReplay();
  const game = games[index];
  if (!game) return null;
  const won = isWin(game);
  const them = opponent(game.opponent_id);
  const by = Math.abs(marginOf(game));
  return (
    <div className="stage-in" style={{ ...gameColors(team.id, game.opponent_id), "--light": teamColor(won ? team.id : game.opponent_id) } as CSSProperties}>
      <div className="stage-light" aria-hidden="true" />
      <Close />
      <p className="stage-day">
        {day(game.date)}, {game.home ? "at home" : "away"}. Final{game.overtime ? " after overtime" : ""}
      </p>
      <div className="stage-score">
        <span className={won ? "won" : undefined}>
          <TeamLogo id={team.id} size={128} />
          <b className="num">{game.team_score}</b>
        </span>
        <span className={won ? undefined : "won"}>
          <b className="num">{game.opponent_score}</b>
          <TeamLogo id={game.opponent_id} size={128} />
        </span>
      </div>
      <h1 id="stage-h">
        {won ? `${team.city} wins by ${by}` : `${them.city} wins by ${by}`}
      </h1>
      <Said game={game} won={won} />
      <div className="stage-cards">
        <Best game={game} />
        <SoFar index={index} />
        <NextUp index={index} />
      </div>
      <GameButtons game={game} index={index} />
      <FirstTime />
    </div>
  );
}

// What the app said before the game, next to what happened.
function Said({ game, won }: { game: SeasonGame; won: boolean }) {
  const { team, ownPlans } = useReplay();
  const { close } = usePlay();
  const win = useResource(() => getWinChance(team.id, game.game_id), [team.id, game.game_id]);
  const mine = ownPlans[planKey(team.id, game.game_id)];
  if (!win.data) return <p className="stage-said"> </p>;
  const p = win.data.win_probability;
  if (mine?.win_probability)
    return (
      <p className="stage-said">
        Your plan: <b>{pct(mine.win_probability)}</b> to win. The usual minutes: <b>{pct(p)}</b>.{" "}
        <Link to={`/season/game/${game.game_id}`} onClick={close}>
          What the coach did
        </Link>
      </p>
    );
  const level = Math.round(p * 100) === 50;
  return (
    <p className="stage-said">
      The app gave you <b>{pct(p)}</b> with the usual minutes.{" "}
      {level ? "It saw a level game." : p > 0.5 === won ? "The favourite won." : "The underdog won."}
    </p>
  );
}

const count = (x: number, word: string) => `${x.toFixed(0)} ${word}${Math.round(x) === 1 ? "" : "s"}`;

function Best({ game }: { game: SeasonGame }) {
  const { team } = useReplay();
  const { close } = usePlay();
  const r = useResource(async () => {
    const [box, roster] = await Promise.all([getBoxScore(team.id, game.game_id), getGamePlayers(team.id, game.game_id)]);
    const before = new Map(roster.players.map((p) => [p.player_id, p.prediction?.points ?? null] as const));
    return box.players
      .filter((p) => p.played)
      .sort((a, b) => b.points - a.points || b.rebounds + b.assists - a.rebounds - a.assists)
      .slice(0, 3)
      .map((p) => ({ ...p, expected: before.get(p.player_id) ?? null }));
  }, [team.id, game.game_id]);
  return (
    <section className="board stage-best" aria-labelledby="best-h">
      <header>
        <h2 id="best-h">Top scorers of {team.city}</h2>
        <Link to={`/season/game/${game.game_id}?view=box`} onClick={close}>
          Full box score
        </Link>
      </header>
      {r.status === "error" && <p className="dim">The box score did not load.</p>}
      <ul>
        {(r.data ?? []).map((p) => (
          <li key={p.player_id}>
            <PlayerAvatar id={p.player_id} size={46} />
            <span>
              <b>{lastName(p.name)}</b>
              <small>
                {count(p.rebounds, "rebound")}, {count(p.assists, "assist")}
              </small>
            </span>
            <span className="stage-points">
              <b className="num">{p.points.toFixed(0)}</b>
              <small>{p.expected === null ? "points" : `${p.expected.toFixed(0)} expected`}</small>
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function SoFar({ index }: { index: number }) {
  const { games, opponent } = useReplay();
  const done = games.slice(0, index + 1);
  const words = streakWords(streak(done));
  return (
    <section className="board stage-sofar" aria-labelledby="sofar-h">
      <h2 id="sofar-h">Season</h2>
      <b className="huge num">{record(done)}</b>
      <p>{index + 1 === games.length ? "The season is over" : words ?? `${games.length - done.length} games left`}</p>
      <ol aria-label="Last 5 games, the latest on the right">
        {done.slice(-5).map((g) => (
          <li key={g.game_id} title={`${day(g.date)}, ${opponent(g.opponent_id).name}, ${g.team_score}-${g.opponent_score}`}>
            <TeamLogo id={g.opponent_id} size={28} />
            <WinLoss won={isWin(g)} small />
          </li>
        ))}
      </ol>
    </section>
  );
}

function NextUp({ index }: { index: number }) {
  const { team, games, opponent } = useReplay();
  const next = games[index + 1];
  const id = games[index]!.game_id;
  const news = useResource(async () => {
    if (!next) return null;
    const [before, now, squad] = await Promise.all([getGamePlayers(team.id, id), getGamePlayers(team.id, next.game_id), getRoster(team.id, next.date)]);
    return newsBetween(before.players, now.players, new Map(squad.players.map((p) => [p.player_id, p.games])));
  }, [team.id, id, next?.game_id]);
  const win = useResource(async () => (next ? getWinChance(team.id, next.game_id) : null), [team.id, next?.game_id]);
  if (!next) return null;
  const off = Math.round((Date.parse(next.date) - Date.parse(games[index]!.date)) / 86400000) - 1;
  return (
    <section className="board stage-next" aria-labelledby="next-h">
      <h2 id="next-h">Next game</h2>
      <div className="with-media">
        <TeamLogo id={next.opponent_id} size={46} />
        <span>
          <b>
            {next.home ? "vs" : "at"} {opponent(next.opponent_id).name}
          </b>
          <small>
            {day(next.date)}, {off === 0 ? "no day off" : off === 1 ? "1 day off" : `${off} days off`}
          </small>
        </span>
      </div>
      {win.data && (
        <p className="stage-chance">
          <b className="num">{pct(win.data.win_probability)}</b> to win <small>with the usual minutes</small>
        </p>
      )}
      <p>
        {!news.data ? " " : (
          <>
            {news.data.out.length > 0 && <span className="stage-out">{nameList(news.data.out.map((p) => lastName(p.name)))} out now. </span>}
            {news.data.back.length > 0 && <span className="stage-back">{nameList(news.data.back.map((p) => lastName(p.name)))} back. </span>}
            {news.data.out.length + news.data.back.length === 0 && "The same key players."}
          </>
        )}
      </p>
    </section>
  );
}

function GameButtons({ game, index }: { game: SeasonGame; index: number }) {
  const { games, setPlayed } = useReplay();
  const { close, playNext } = usePlay();
  const navigate = useNavigate();
  const go = (to: string) => {
    close();
    navigate(to);
  };
  const last = index + 1 >= games.length;
  return (
    <div className="stage-buttons">
      <button className="btn big" onClick={() => go(`/season/game/${game.game_id}`)}>
        Look back
      </button>
      {last ? (
        <button className="btn primary big" onClick={() => go("/season")}>
          See the season
        </button>
      ) : (
        <button className="btn primary big" autoFocus onClick={() => go("/plan?tab=rotation")}>
          Plan the next game
        </button>
      )}
      {last ? (
        <button className="btn big" onClick={() => { close(); setPlayed(0); }}>
          Start again
        </button>
      ) : (
        <button className="btn big" onClick={playNext}>
          Play the next game
        </button>
      )}
    </div>
  );
}

const WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

function Run({ play }: { play: Play & { kind: "run" } }) {
  const { team, games } = useReplay();
  const { stop } = usePlay();
  const done = games.slice(0, play.at);
  const words = streakWords(streak(done));
  const last = done[done.length - 1];
  const won = last ? isWin(last) : true;
  return (
    <div className="stage-in run" style={{ ...gameColors(team.id, last?.opponent_id), "--light": teamColor(won || !last ? team.id : last.opponent_id) } as CSSProperties}>
      <div className="stage-light" aria-hidden="true" />
      {!play.running && <Close />}
      <div className="run-side">
        <TeamLogo id={team.id} size={76} />
        <b className="run-record num">{record(done)}</b>
        <p>{words ?? `${play.at} of ${games.length} games`}</p>
        {play.running ? (
          <>
            <h1 id="stage-h" className="sr-only">
              The season moves on
            </h1>
            <span className="run-bar" aria-hidden="true">
              <i style={{ width: `${(100 * (play.at - play.from)) / Math.max(1, play.goal.until - play.from)}%` }} />
            </span>
            <button className="btn big" autoFocus onClick={stop}>
              Stop here
            </button>
          </>
        ) : (
          <RunStory play={play} />
        )}
      </div>
      <Month at={play.at} from={play.from} />
    </div>
  );
}

// The month of the last game. Each result falls on its day.
function Month({ at, from }: { at: number; from: number }) {
  const { games, opponent } = useReplay();
  const shown = games[Math.min(games.length - 1, Math.max(0, at - 1))]!;
  const key = shown.date.slice(0, 7);
  const [year, mon] = key.split("-").map(Number) as [number, number];
  const days = new Date(Date.UTC(year, mon, 0)).getUTCDate();
  const offset = (new Date(Date.UTC(year, mon - 1, 1)).getUTCDay() + 6) % 7;
  const cells = Array.from({ length: Math.ceil((offset + days) / 7) * 7 }, (_, k) => k - offset + 1);
  const byDate = new Map(games.map((g, i) => [g.date, { g, i }]));
  const ofMonth = games.filter((g, i) => i < at && g.date.startsWith(key));
  return (
    <section className="run-month" aria-label={`${MONTHS[mon - 1]} ${year}`}>
      <header>
        <h2>{MONTHS[mon - 1]}</h2>
        <span className="num">{ofMonth.length > 0 && record(ofMonth)}</span>
      </header>
      <div className="run-grid" key={key}>
        {WEEK.map((w) => (
          <span key={w} className="run-week">
            {w}
          </span>
        ))}
        {cells.map((d, k) => {
          const hit = d >= 1 && d <= days ? byDate.get(`${key}-${String(d).padStart(2, "0")}`) : undefined;
          const state = !hit ? "" : hit.i >= at ? " later" : `${isWin(hit.g) ? " win" : " loss"}${hit.i === at - 1 ? " now" : ""}${hit.i >= from ? " new" : ""}`;
          return (
            <div key={k} className={`run-day${d < 1 || d > days ? " none" : ""}${state}`}>
              {d >= 1 && d <= days && <small>{d}</small>}
              {hit && <TeamLogo id={hit.g.opponent_id} size={34} />}
              {hit && hit.i < at && (
                <b className="num" title={opponent(hit.g.opponent_id).name}>
                  {hit.g.team_score}-{hit.g.opponent_score}
                </b>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}

// What happened in the run, and where to go from here.
function RunStory({ play }: { play: Play & { kind: "run" } }) {
  const { team, games, opponent, setPlayed } = useReplay();
  const { close, run } = usePlay();
  const navigate = useNavigate();
  const goals = useGoals();
  const errors = useResource(() => getPredictionErrors(team.id), [team.id]);
  const part = games.slice(play.from, play.at);
  const story = stretchOf(part, errors.data?.games ?? null);
  const over = play.at >= games.length;
  const line = (g: SeasonGame) => `${g.team_score}-${g.opponent_score} ${g.home ? "against" : "at"} ${opponent(g.opponent_id).name}`;
  const again = goals.find((g) => (play.goal.careful ? g.careful : g.label === play.goal.label || g.until === games.length)) ?? goals[0];
  return (
    <>
      <h1 id="stage-h">{play.why ?? (over ? "The season is over" : `${record(part)} in ${gameCount(part.length)}`)}</h1>
      <dl className="run-facts">
        {(play.why || over) && (
          <>
            <dt>This run</dt>
            <dd>
              <b className="num">{record(part)}</b> in {gameCount(part.length)}
            </dd>
          </>
        )}
        {story.best && (
          <>
            <dt>Best win</dt>
            <dd>{line(story.best)}</dd>
          </>
        )}
        {story.worst && (
          <>
            <dt>Worst loss</dt>
            <dd>{line(story.worst)}</dd>
          </>
        )}
        {story.said && (
          <>
            <dt>The app</dt>
            <dd>
              Right in {story.said.right} of {gameCount(story.said.of)}.
            </dd>
          </>
        )}
      </dl>
      <div className="stage-buttons">
        {over ? (
          <>
            <button className="btn primary big" autoFocus onClick={() => { close(); navigate("/season"); }}>
              See the season
            </button>
            <button className="btn big" onClick={() => { close(); setPlayed(0); }}>
              Start again
            </button>
          </>
        ) : (
          <button className="btn primary big" autoFocus onClick={() => { close(); navigate("/plan?tab=rotation"); }}>
            Plan the next game
          </button>
        )}
        {again && !over && (
          <button className="btn big" onClick={() => run(again)}>
            Keep going
          </button>
        )}
      </div>
      <FirstTime />
    </>
  );
}
