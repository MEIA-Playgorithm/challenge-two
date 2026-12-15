import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { MY_TEAM_ID, getSeasonGames, type Locks, type PlanScore, type PlanScoreRequest, type Profile, type SeasonGame, type TeamSeason } from "../api";
import { useResource, type Resource } from "../hooks/useResource";
import { Await, Empty } from "../components/ui";

const KEY = "playgorithm.replay";
const PLAN_KEY = "playgorithm.plan"; // the game plan of the next game, kept for the browser tab
const PLAYED_KEY = "playgorithm.played";
export const DEMO_PLAYED = 51; // the replay point just before 6 February 2026 against Miami

function readStored(): number {
  const raw = window.localStorage.getItem(KEY);
  const n = raw === null ? DEMO_PLAYED : Number(raw);
  return Number.isInteger(n) && n >= 0 ? n : DEMO_PLAYED;
}

function readSession<T>(key: string): T | null {
  try {
    const raw = window.sessionStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

function writeSession(key: string, value: unknown) {
  if (value === null) window.sessionStorage.removeItem(key);
  else window.sessionStorage.setItem(key, JSON.stringify(value));
}

// What the coach is editing: the request of the next plan to refresh.
export type PlanDraft = {
  locks: Locks;
  profile: Profile;
  pairs: number[] | null; // AHP sliders behind custom weights
  max_rotation: number;
  caps: Record<string, number> | null; // minute caps taken from the 3-game plan
};

export type TriedPlan = { label: string; summary: string; score: PlanScore; pairs: number[] | null; own: boolean };

// One game plan for the next game, read by every game-day screen: the hub edits it, the game plays it,
// the review scores it.
export type GamePlanState = { gameId: string; draft: PlanDraft; tried: TriedPlan[]; current: number };

// The plan a game was played with. "live": the game is on the Game screen and the replay point has not
// moved yet; "final": the game ended and the replay point moved past it.
export type PlayedPlan = { gameId: string; request: PlanScoreRequest; label: string; win_probability: number | null; status: "live" | "final" };

export const draftOf = (score: PlanScore, pairs: number[] | null): PlanDraft => ({
  locks: score.request.locks,
  profile: score.request.profile,
  pairs,
  max_rotation: score.request.max_rotation,
  caps: score.request.caps ?? null,
});

type ReplayValue = {
  season: Resource<TeamSeason>;
  played: number;
  setPlayed: (n: number) => void;
  games: SeasonGame[];
  nextGame: SeasonGame | null;
  lastGame: SeasonGame | null;
  opponent: (id: string) => { city: string; name: string; abbr: string };
  gamePlan: GamePlanState | null;
  setGamePlan: (update: (g: GamePlanState | null) => GamePlanState | null) => void;
  locksCleared: boolean;
  dismissLocksCleared: () => void;
  playedPlan: PlayedPlan | null;
  liveGame: SeasonGame | null; // the next game while it is being played
  startGame: (plan: Omit<PlayedPlan, "status">) => void;
  finishGame: () => void; // the final buzzer: the replay point moves past the game
};

const ReplayContext = createContext<ReplayValue | null>(null);

export function ReplayProvider({ children }: { children: ReactNode }) {
  const season = useResource(() => getSeasonGames(MY_TEAM_ID), []);
  const [played, setPlayedRaw] = useState(readStored);
  const [gamePlan, setGamePlanRaw] = useState<GamePlanState | null>(() => readSession(PLAN_KEY));
  const [playedPlan, setPlayedPlan] = useState<PlayedPlan | null>(() => readSession(PLAYED_KEY));
  const [locksCleared, setLocksCleared] = useState(false);
  const games = useMemo(() => season.data?.games ?? [], [season.data]);
  const bounded = Math.min(played, games.length);
  const nextGame = games[bounded] ?? null;

  useEffect(() => {
    if (games.length) window.localStorage.setItem(KEY, String(bounded)); // never overwrite while loading
  }, [bounded, games.length]);
  useEffect(() => writeSession(PLAN_KEY, gamePlan), [gamePlan]);
  useEffect(() => writeSession(PLAYED_KEY, playedPlan), [playedPlan]);

  const setPlayed = useCallback((n: number) => {
    setPlayedRaw(n);
    setGamePlanRaw((g) => {
      if (g?.tried.some((t) => t.own)) setLocksCleared(true);
      return null;
    });
    setPlayedPlan((p) => (p?.status === "live" ? null : p)); // moving the replay point abandons a game in progress
  }, []);

  const liveGame = playedPlan?.status === "live" && nextGame?.game_id === playedPlan.gameId ? nextGame : null;

  const value = useMemo<ReplayValue>(
    () => ({
      season,
      played: bounded,
      setPlayed,
      games,
      nextGame,
      lastGame: bounded > 0 ? (games[bounded - 1] ?? null) : null,
      opponent: (id) => season.data?.teams?.[id] ?? { city: id, name: id, abbr: id.slice(-3) },
      gamePlan,
      setGamePlan: (update) => setGamePlanRaw(update),
      locksCleared,
      dismissLocksCleared: () => setLocksCleared(false),
      playedPlan,
      liveGame,
      startGame: (plan) => setPlayedPlan({ ...plan, status: "live" }),
      finishGame: () => {
        if (!liveGame) return;
        setPlayedPlan((p) => (p ? { ...p, status: "final" } : p));
        setGamePlanRaw(null);
        setPlayedRaw(bounded + 1);
      },
    }),
    [season, bounded, setPlayed, games, nextGame, gamePlan, locksCleared, playedPlan, liveGame],
  );
  return <ReplayContext.Provider value={value}>{children}</ReplayContext.Provider>;
}

export function useReplay(): ReplayValue {
  const ctx = useContext(ReplayContext);
  if (!ctx) throw new Error("useReplay outside ReplayProvider");
  return ctx;
}

// Views that need the schedule show its loading, empty or error state instead of their own content.
export function SeasonGate({ children }: { children: ReactNode }) {
  const { season, games } = useReplay();
  if (games.length) return <>{children}</>;
  return (
    <div className="page">
      <Await r={season} what="the season" isEmpty={(d) => d.games.length === 0} empty={<Empty title="No games in this season">The schedule for this team is empty. Check the data with the Data view.</Empty>}>
        {() => null}
      </Await>
    </div>
  );
}
