import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { getSeasonGames, type Locks, type PlanScore, type Profile, type SeasonGame, type TeamSeason } from "../api";
import { useResource, type Resource } from "../hooks/useResource";
import { PageFrame } from "../components/Frame";
import { Await, Empty } from "../components/ui";
import { day } from "../lib/format";

const KEY = "playgorithm.replay";
const PLAN_KEY = "playgorithm.plan.v2"; // the game plan of the next game, kept for the browser tab
const TEAM_KEY = "playgorithm.team";
const ACCOUNTS_KEY = "playgorithm.accounts.v1"; // where the coach left each team, kept for the browser tab
const OWN_KEY = "playgorithm.own.v1"; // the plans that the coach made for games that are now played
const OWN_MOST = 30;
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
  else
    try {
      window.sessionStorage.setItem(key, JSON.stringify(value));
    } catch {
      // The storage of the tab is full: the app works on, and only a reload forgets this.
    }
}

// What the coach is editing: the request of the next plan to refresh.
export type PlanDraft = {
  locks: Locks;
  profile: Profile;
  pairs: number[] | null; // AHP sliders behind custom weights
  max_rotation: number;
  caps: Record<string, number>; // the most minutes of a player, from the coach or from the next games plan; {} is none
};

export type TriedPlan = { label: string; summary: string; score: PlanScore; pairs: number[] | null; own: boolean };

// One game plan for the next game, read by every game-day screen.
export type GamePlanState = { gameId: string; draft: PlanDraft; tried: TriedPlan[]; current: number };

// A team that the coach worked with: its day, its game plan and 1 line that says where he left it.
export type Account = { teamId: string; played: number; gamePlan: GamePlanState | null; note: string };

export const draftOf = (score: PlanScore, pairs: number[] | null): PlanDraft => ({
  locks: score.request.locks,
  profile: score.request.profile,
  pairs,
  max_rotation: score.request.max_rotation,
  caps: score.request.caps,
});

type Team = { id: string; city: string; name: string; abbr: string };

export const planKey = (teamId: string, gameId: string) => `${teamId} ${gameId}`;

type ReplayValue = {
  team: Team; // the team the coach works for
  teams: TeamSeason["teams"]; // every team, to pick from
  setTeam: (id: string) => void; // like a switch of account: each team keeps its own day and plan
  accounts: Account[]; // the teams left before, the last one first
  season: Resource<TeamSeason>;
  played: number;
  setPlayed: (n: number) => void;
  playTo: (n: number) => void; // forward, by playing: the plan of the coach is kept for Look back
  ownPlans: Record<string, PlanScore>; // by team and game (planKey): the plan that the coach had when the game was played
  games: SeasonGame[];
  nextGame: SeasonGame | null;
  lastGame: SeasonGame | null;
  opponent: (id: string) => { city: string; name: string; abbr: string };
  gamePlan: GamePlanState | null;
  setGamePlan: (update: (g: GamePlanState | null) => GamePlanState | null) => void;
  setPlanOf: (teamId: string, gameId: string, update: (g: GamePlanState) => GamePlanState) => void; // also for a team that the coach has left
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
  const [accounts, setAccounts] = useState<Account[]>(() => readSession(ACCOUNTS_KEY) ?? []);
  const games = useMemo(() => season.data?.games ?? [], [season.data]);
  const bounded = Math.min(played, games.length);
  const nextGame = games[bounded] ?? null;

  useEffect(() => {
    if (games.length) window.localStorage.setItem(KEY, String(bounded)); // never overwrite while loading
  }, [bounded, games.length]);
  useEffect(() => writeSession(PLAN_KEY, gamePlan), [gamePlan]);
  useEffect(() => window.localStorage.setItem(TEAM_KEY, teamId), [teamId]);
  useEffect(() => writeSession(ACCOUNTS_KEY, accounts), [accounts]);

  const setTeam = useCallback(
    (id: string) => {
      if (id === teamId) return;
      const back = accounts.find((a) => a.teamId === id);
      const wins = games.slice(0, bounded).filter((g) => g.team_score > g.opponent_score).length;
      const left: Account = {
        teamId,
        played: games.length ? bounded : played,
        gamePlan,
        note: games.length ? `${wins}-${bounded - wins}, ${nextGame ? `next game ${day(nextGame.date, false)}` : "season over"}` : "",
      };
      setAccounts([left, ...accounts.filter((a) => a.teamId !== id && a.teamId !== teamId)]);
      setTeamId(id);
      setPlayedRaw(back?.played ?? left.played); // a team opened for the first time starts at the same point of the season
      setGamePlanRaw(back?.gamePlan ?? null);
      setLocksCleared(false);
    },
    [teamId, accounts, games, bounded, played, gamePlan, nextGame],
  );

  const shownTeam = useRef(teamId);
  shownTeam.current = teamId;
  const setPlanOf = useCallback((id: string, gameId: string, update: (g: GamePlanState) => GamePlanState) => {
    if (id === shownTeam.current) setGamePlanRaw((g) => (g?.gameId === gameId ? update(g) : g));
    else setAccounts((all) => all.map((a) => (a.teamId === id && a.gamePlan?.gameId === gameId ? { ...a, gamePlan: update(a.gamePlan) } : a)));
  }, []);

  const setPlayed = useCallback(
    (n: number) => {
      setPlayedRaw(n);
      if (gamePlan?.tried.some((t) => t.own)) setLocksCleared(true);
      setGamePlanRaw(null);
    },
    [gamePlan],
  );

  const [ownPlans, setOwnPlans] = useState<Record<string, PlanScore>>(() => readSession(OWN_KEY) ?? {});
  useEffect(() => writeSession(OWN_KEY, ownPlans), [ownPlans]);
  const playTo = useCallback(
    (n: number) => {
      const mine = gamePlan?.tried[gamePlan.current];
      if (gamePlan && mine?.own && gamePlan.gameId === nextGame?.game_id && n > bounded)
        setOwnPlans((all) => {
          const key = planKey(teamId, gamePlan.gameId);
          return Object.fromEntries([...Object.entries(all).filter(([k]) => k !== key), [key, mine.score] as const].slice(-OWN_MOST));
        });
      setPlayedRaw(n);
      if (n !== bounded) setGamePlanRaw(null);
      setLocksCleared(false);
    },
    [teamId, gamePlan, nextGame, bounded],
  );

  const value = useMemo<ReplayValue>(
    () => ({
      team: { id: teamId, city: teams[teamId]?.city ?? "", name: teams[teamId]?.name ?? "", abbr: teams[teamId]?.abbr || (teams[teamId]?.name ?? "") },
      teams,
      setTeam,
      accounts,
      season,
      played: bounded,
      setPlayed,
      playTo,
      ownPlans,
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
      setPlanOf,
      locksCleared,
      dismissLocksCleared: () => setLocksCleared(false),
    }),
    [teamId, teams, setTeam, accounts, season, bounded, setPlayed, playTo, ownPlans, games, nextGame, gamePlan, setPlanOf, locksCleared],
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
      <Await r={season} what="the season" frame={<PageFrame />} isEmpty={(d) => d.games.length === 0} empty={<Empty title="No games in this season">The schedule for this team is empty. Check the data with the Data view.</Empty>}>
        {() => null}
      </Await>
    </div>
  );
}
