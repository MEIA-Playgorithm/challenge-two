import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { getSeasonGames, type Locks, type PlanScore, type Profile, type SeasonGame, type TeamSeason } from "../api";
import { useResource, type Resource } from "../hooks/useResource";
import { Await, Empty } from "../components/ui";

const KEY = "playgorithm.replay";
const PLAN_KEY = "playgorithm.plan.v2"; // the game plan of the next game, kept for the browser tab
const TEAM_KEY = "playgorithm.team";
const DEFAULT_TEAM_ID = "1610612738"; // Boston Celtics, until the coach picks a team
export const DEMO_PLAYED = 51; // the replay point of a first visit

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
  caps: Record<string, number>; // minute caps taken from the 3-game plan; {} is none
};

export type TriedPlan = { label: string; summary: string; score: PlanScore; pairs: number[] | null; own: boolean };

// One game plan for the next game, read by every game-day screen.
export type GamePlanState = { gameId: string; draft: PlanDraft; tried: TriedPlan[]; current: number };

export const draftOf = (score: PlanScore, pairs: number[] | null): PlanDraft => ({
  locks: score.request.locks,
  profile: score.request.profile,
  pairs,
  max_rotation: score.request.max_rotation,
  caps: score.request.caps,
});

type Team = { id: string; city: string; name: string; abbr: string };

type ReplayValue = {
  team: Team; // the team the coach works for
  teams: TeamSeason["teams"]; // every team, to pick from
  setTeam: (id: string) => void;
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
};

const ReplayContext = createContext<ReplayValue | null>(null);

export function ReplayProvider({ children }: { children: ReactNode }) {
  const [teamId, setTeamId] = useState(() => window.localStorage.getItem(TEAM_KEY) ?? DEFAULT_TEAM_ID);
  const loaded = useResource(() => getSeasonGames(teamId), [teamId]);
  // The last answer stays while a new one loads: its team names are still good, its games are not.
  const teams = useMemo(() => loaded.data?.teams ?? {}, [loaded.data]);
  const season = useMemo(() => ({ ...loaded, data: loaded.data?.team_id === teamId ? loaded.data : null }), [loaded, teamId]);
  const [played, setPlayedRaw] = useState(readStored);
  const [gamePlan, setGamePlanRaw] = useState<GamePlanState | null>(() => readSession(PLAN_KEY));
  const [locksCleared, setLocksCleared] = useState(false);
  const games = useMemo(() => season.data?.games ?? [], [season.data]);
  const bounded = Math.min(played, games.length);
  const nextGame = games[bounded] ?? null;

  useEffect(() => {
    if (games.length) window.localStorage.setItem(KEY, String(bounded)); // never overwrite while loading
  }, [bounded, games.length]);
  useEffect(() => writeSession(PLAN_KEY, gamePlan), [gamePlan]);
  useEffect(() => window.localStorage.setItem(TEAM_KEY, teamId), [teamId]);

  const setTeam = useCallback((id: string) => {
    setTeamId(id);
    setGamePlanRaw(null);
    setLocksCleared(false);
  }, []);

  const setPlayed = useCallback(
    (n: number) => {
      setPlayedRaw(n);
      if (gamePlan?.tried.some((t) => t.own)) setLocksCleared(true);
      setGamePlanRaw(null);
    },
    [gamePlan],
  );

  const value = useMemo<ReplayValue>(
    () => ({
      team: { id: teamId, city: teams[teamId]?.city ?? "", name: teams[teamId]?.name ?? "", abbr: teams[teamId]?.abbr || (teams[teamId]?.name ?? "") },
      teams,
      setTeam,
      season,
      played: bounded,
      setPlayed,
      games,
      nextGame,
      lastGame: bounded > 0 ? (games[bounded - 1] ?? null) : null,
      opponent: (id) => {
        const t = teams[id];
        if (!t) return { city: id, name: id, abbr: id.slice(-3) };
        return { ...t, abbr: t.abbr || t.name || t.city || id }; // an empty abbr shows the team name, never an invented code
      },
      gamePlan,
      setGamePlan: (update) => setGamePlanRaw(update),
      locksCleared,
      dismissLocksCleared: () => setLocksCleared(false),
    }),
    [teamId, teams, setTeam, season, bounded, setPlayed, games, nextGame, gamePlan, locksCleared],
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
