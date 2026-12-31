import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { getGamePlayers, getPredictionErrors, getRoster } from "../api";
import { newsBetween, streak } from "../lib/stretch";
import { useReplay } from "./replay";

// The season moves here, and only forward: 1 game, or many games that run by themselves until a goal.
// The results are the real ones, so nothing is computed. The other pages move once, when the run stops.
export type Goal = { label: string; until: number; careful?: boolean }; // careful: stop when the coach should look
export type Play =
  | { kind: "game"; index: number } // the result of this game is on the screen
  | { kind: "run"; from: number; at: number; goal: Goal; running: boolean; why: string | null };

type PlayValue = {
  play: Play | null;
  playNext: () => void;
  run: (goal: Goal) => void;
  stop: () => void;
  close: () => void;
};

const BEAT = 420; // milliseconds for each game of a short run
const FAST = 150; // and of a long one
const LONG = 20; // games

const PlayContext = createContext<PlayValue | null>(null);

export function PlayProvider({ children }: { children: ReactNode }) {
  const { team, games, played, playTo } = useReplay();
  const [play, setPlay] = useState<Play | null>(null);
  const to = useRef(playTo);
  to.current = playTo;

  const playNext = useCallback(() => {
    if (played >= games.length) return;
    setPlay({ kind: "game", index: played });
    to.current(played + 1);
  }, [played, games.length]);

  const run = useCallback(
    (goal: Goal) => {
      if (goal.until <= played) return;
      void getPredictionErrors(team.id).catch(() => null); // the story at the end needs it
      const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (calm && !goal.careful) {
        setPlay({ kind: "run", from: played, at: goal.until, goal, running: false, why: null });
        to.current(goal.until);
      } else setPlay({ kind: "run", from: played, at: played, goal, running: true, why: null });
    },
    [played, team.id],
  );

  const settle = useCallback((p: Play & { kind: "run" }, why: string | null) => {
    setPlay({ ...p, running: false, why });
    to.current(p.at);
  }, []);

  // 1 beat of a run: the next result, then the question if the coach should look.
  useEffect(() => {
    if (play?.kind !== "run" || !play.running) return;
    if (play.at >= play.goal.until) return settle(play, null);
    let live = true;
    const wait = play.goal.until - play.from > LONG ? FAST : BEAT;
    const timer = window.setTimeout(() => {
      const at = play.at + 1;
      const next = { ...play, at };
      if (!play.goal.careful) return setPlay(next);
      const done = games.slice(0, at);
      const lost = -streak(done);
      if (lost === 3 || (lost > 0 && lost % 5 === 0)) return settle(next, `${lost} losses in a row`); // not again after each new loss
      const [before, now] = [games[at - 1], games[at]];
      if (!before || !now) return setPlay(next);
      Promise.all([getGamePlayers(team.id, before.game_id), getGamePlayers(team.id, now.game_id), getRoster(team.id, now.date)])
        .then(([a, b, squad]) => {
          if (!live) return;
          const { out, back } = newsBetween(a.players, b.players, new Map(squad.players.map((p) => [p.player_id, p.games])));
          const why = out[0] ? `${out[0].name} is out` : back[0] ? `${back[0].name} is back` : null;
          if (why) settle(next, why);
          else setPlay(next);
        })
        .catch(() => live && setPlay(next)); // without the players, the run goes on
    }, wait);
    return () => {
      live = false;
      window.clearTimeout(timer);
    };
  }, [play, games, team.id, settle]);

  const stop = useCallback(() => play?.kind === "run" && play.running && settle(play, "You stopped here"), [play, settle]);
  const close = useCallback(() => {
    if (play?.kind === "run" && play.running) to.current(play.at);
    setPlay(null);
  }, [play]);
  // Another team has another season.
  useEffect(() => setPlay(null), [team.id]);

  const value = useMemo(() => ({ play, playNext, run, stop, close }), [play, playNext, run, stop, close]);
  return <PlayContext.Provider value={value}>{children}</PlayContext.Provider>;
}

export function usePlay(): PlayValue {
  const ctx = useContext(PlayContext);
  if (!ctx) throw new Error("usePlay outside PlayProvider");
  return ctx;
}
