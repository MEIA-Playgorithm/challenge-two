// The only data access of the app: one function per route of docs/SPEC_V2.md section 5.
// Today every function answers from the mock layer (./mock). To use the real backend, replace the body
// of each function with a fetch to the same route; nothing outside src/api/ needs to change.
import * as data from "./mock/data";
import { EVIDENCE, MODELS, playerRoles } from "./mock/evidence";
import { BOS, DEMO_GAME_ID, GAMES, PLAYERS, SEASON_START, TEAMS, gameById } from "./mock/facts";
import { LIMITS, ahp, poolFrom, profileWeights, profilesList, solve, valueOfMinutes } from "./mock/plan";
import { substitutionOrder } from "./mock/mdp";
import { gameRead, scorePlan } from "./mock/gameplan";
import { horizon } from "./mock/horizon";
import { playByPlay } from "./mock/pbp";
import { LEAGUE_RATE, boxScore, expectedWins, gameOrThrow, gamePlayers, predictionErrors, roster, winChance } from "./mock/predict";
import type {
  AhpRequest,
  CatalogueSource,
  Evidence,
  ExpectedWins,
  GameBoxScore,
  GameRead,
  HorizonPlan,
  HorizonRequest,
  PlanScore,
  PlanScoreRequest,
  PlayByPlay,
  GameReview,
  GamePlayers,
  Health,
  InjuryAudit,
  ModelSummary,
  PlanRequest,
  PlanResult,
  PlayerRoles,
  PredictionErrors,
  Priorities,
  SubstitutionsRequest,
  SubstitutionsResult,
  Table,
  TablePage,
  TableSummary,
  TeamRoster,
  TeamSeason,
  TradeRequest,
  TradeResult,
  TrainingSpec,
} from "./types";

export * from "./types";
export { BOS as MY_TEAM_ID, DEMO_GAME_ID, SEASON_START as SEASON };

export class RequestError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string,
  ) {
    super(detail);
  }
}

// ?state=loading|empty|error|slow|offline previews the screen states without a backend.
export type PreviewState = "loading" | "empty" | "error" | "slow" | "offline" | null;
export function previewState(): PreviewState {
  const s = new URLSearchParams(window.location.search).get("state");
  return s === "loading" || s === "empty" || s === "error" || s === "slow" || s === "offline" ? s : null;
}

function respond<T>(make: () => T, opts: { empty?: () => T; delay?: number } = {}): Promise<T> {
  const state = previewState();
  if (state === "loading") return new Promise<T>(() => {});
  const delay = state === "slow" ? 7000 : (opts.delay ?? 220);
  return new Promise<T>((resolve, reject) => {
    window.setTimeout(() => {
      if (state === "error") return reject(new RequestError(503, "The backend did not answer. This is the error preview (?state=error)."));
      try {
        resolve(state === "empty" && opts.empty ? opts.empty() : make());
      } catch (e) {
        const err = e as { status?: number; detail?: string };
        reject(new RequestError(err.status ?? 500, err.detail ?? String(e)));
      }
    }, delay);
  });
}

function checkTeam(teamId: string) {
  if (teamId !== BOS) throw { status: 404, detail: `The prototype data covers the Boston Celtics only, not team ${teamId}.` };
}

// GET /health
export const getHealth = () =>
  respond<Health>(() => {
    const offline = previewState() === "offline";
    return {
      status: offline ? "degraded" : "ok",
      version: "prototype",
      services: { ml: true, decisions: !offline, database: true },
      models: { game_result: true, availability: true, player_minutes: true, player_performance: true },
    };
  }, { delay: 120 });

// POST /preparation
export const runPreparation = () =>
  respond(() => ({ tables: [{ name: "games", rows: 8283 }, { name: "team_games", rows: 16566 }, { name: "player_games", rows: 184_210 }] }), { delay: 900 });

// GET /season/{team_id}/games
export const getSeasonGames = (teamId: string) =>
  respond<TeamSeason>(
    () => {
      checkTeam(teamId);
      return { season_start: SEASON_START, team_id: teamId, games: GAMES, teams: TEAMS };
    },
    { empty: () => ({ season_start: SEASON_START, team_id: teamId, games: [], teams: TEAMS }) },
  );

// GET /season/{team_id}/roster?before=
export const getRoster = (teamId: string, before: string) =>
  respond<TeamRoster>(
    () => {
      checkTeam(teamId);
      return roster(before);
    },
    { empty: () => ({ season_start: SEASON_START, team_id: teamId, before, players: [] }) },
  );

// GET /season/{team_id}/games/{game_id}/players
// The team_id is the team whose players come back: your team, or the opponent of that game.
export const getGamePlayers = (teamId: string, gameId: string) =>
  respond<GamePlayers>(
    () => {
      const game = gameOrThrow(gameId);
      if (teamId === BOS) return gamePlayers(game, "us");
      if (teamId === game.opponent_id && gameId === DEMO_GAME_ID) return gamePlayers(game, "them");
      throw { status: 404, detail: "Opponent players are in the prototype data only for Miami on 6 February 2026." };
    },
    { empty: () => ({ game_id: gameId, team_id: teamId, date: gameById(gameId)?.date ?? "", technique: "", players: [] }), delay: 300 },
  );

// GET /season/{team_id}/games/{game_id}/box-score
export const getBoxScore = (teamId: string, gameId: string) =>
  respond<GameBoxScore>(() => boxScore(gameOrThrow(gameId).game_id, teamId), { empty: () => ({ game_id: gameId, team_id: teamId, players: [] }) });

// Proposed: GET /season/{team_id}/games/{game_id}/play-by-play. Only for games before the replay point:
// the view asks only for played games.
export async function getPlayByPlay(teamId: string, gameId: string): Promise<PlayByPlay> {
  await respond(() => checkTeam(teamId), { delay: 150 }); // the ?state= previews and the team check
  try {
    return await playByPlay(gameId);
  } catch (e) {
    const err = e as { status?: number; detail?: string };
    throw new RequestError(err.status ?? 500, err.detail ?? String(e));
  }
}

// GET /season/{team_id}/win-chance/{game_id}
export const getWinChance = (teamId: string, gameId: string) =>
  respond(() => {
    checkTeam(teamId);
    return winChance(gameOrThrow(gameId));
  });

// GET /season/{team_id}/prediction-errors
// It returns every game of the season, like the real route; the view keeps the games before the replay point.
export const getPredictionErrors = (teamId: string, playedGames: number) =>
  respond<PredictionErrors>(
    () => {
      checkTeam(teamId);
      return predictionErrors(playedGames); // shortcut: the mock only scores the games the view will show
    },
    { empty: () => ({ team_id: teamId, game_result_technique: "", player_technique: "", games: [] }), delay: 700 },
  );

// GET /season/{team_id}/games/{game_id}/expected-wins?target=
export const getExpectedWins = (teamId: string, gameId: string, target: number | null) =>
  respond<ExpectedWins>(
    () => {
      checkTeam(teamId);
      const idx = GAMES.findIndex((g) => g.game_id === gameId);
      if (idx < 0) throw { status: 404, detail: `Unknown game ${gameId}` };
      return expectedWins(idx, target);
    },
    { delay: 900 },
  );

function planInput(gameId: string, req: PlanRequest | SubstitutionsRequest) {
  const game = gameOrThrow(gameId);
  return {
    pool: poolFrom(gamePlayers(game, "us").players),
    locks: req.locks,
    profile: req.profile,
    rho: req.rho,
    threshold: req.availability_threshold,
    seeds: "seeds" in req ? req.seeds : (1 as const),
    max_rotation: req.max_rotation,
    caps: req.caps,
  };
}

// Proposed: GET /season/{team_id}/games/{game_id}/game-read. The predictions chained into the planner:
// matchup needs, their AHP weights, the plan built with them and its win chance.
export const getGameRead = (teamId: string, gameId: string) =>
  respond<GameRead>(() => {
    checkTeam(teamId);
    return gameRead(gameOrThrow(gameId));
  }, { delay: 600 });

// Proposed: POST /season/{team_id}/games/{game_id}/plan/win-chance. Plans with the coach's choices
// and scores the plan with the win model and the matchup needs.
export const postPlanWinChance = (teamId: string, gameId: string, req: PlanScoreRequest) =>
  respond<PlanScore>(() => {
    checkTeam(teamId);
    return scorePlan(gameOrThrow(gameId), req);
  }, { delay: 450 });

// Proposed: POST /season/{team_id}/games/{game_id}/horizon. The next games planned together.
export const postHorizon = (teamId: string, gameId: string, req: HorizonRequest) =>
  respond<HorizonPlan>(() => {
    checkTeam(teamId);
    return horizon(gameId, req);
  }, { delay: 600 });

// POST /season/{team_id}/games/{game_id}/plan
export const postPlan = (teamId: string, gameId: string, req: PlanRequest) =>
  respond<PlanResult>(() => {
    checkTeam(teamId);
    return solve(planInput(gameId, req));
  }, { delay: 450 });

// POST /season/{team_id}/games/{game_id}/substitutions
export const postSubstitutions = (teamId: string, gameId: string, req: SubstitutionsRequest) =>
  respond<SubstitutionsResult>(() => {
    checkTeam(teamId);
    const input = planInput(gameId, req);
    const plan = solve(input, false);
    return substitutionOrder(input.pool, plan.plan, req.profile, plan.lock_error);
  }, { delay: 500 });

// POST /training
export const postTraining = (spec: TrainingSpec) =>
  respond<ModelSummary>(() => {
    const m = MODELS.find((x) => x.name === spec.name);
    if (!m) throw { status: 422, detail: `The prototype cannot train ${spec.name}.` };
    return m;
  }, { delay: 1500 });

// GET /training/models
export const getModels = () => respond<ModelSummary[]>(() => MODELS, { empty: () => [] });

// GET /training/models/{name}
export const getModel = (name: string) =>
  respond<ModelSummary>(() => {
    const m = MODELS.find((x) => x.name === name);
    if (!m) throw { status: 404, detail: `Model ${name} is not trained.` };
    return m;
  });

// GET /training/models/{name}/evidence
export const getEvidence = (name: string) =>
  respond<Evidence>(() => {
    const e = EVIDENCE[name];
    if (!e) throw { status: 404, detail: `No evidence file for ${name}.` };
    return e;
  });

// GET /priorities/profiles
export const getProfiles = () => respond<Priorities[]>(profilesList, { delay: 80 });

// POST /priorities/ahp
export const postAhp = (req: AhpRequest) => respond<Priorities>(() => ahp(req), { delay: 80 });

// POST /trades/evaluate
export const postTradeEvaluate = (req: TradeRequest) =>
  respond<TradeResult>(() => {
    checkTeam(req.team_id);
    const game = gameOrThrow(req.game_id);
    const ours = gamePlayers(game, "us").players;
    if (req.in.length && req.game_id !== DEMO_GAME_ID) throw { status: 422, detail: "Incoming players are in the prototype data only for the Miami game." };
    const theirs = req.in.length ? gamePlayers(game, "them").players : [];
    const pool = poolFrom(ours);
    const incoming = poolFrom(theirs.filter((p) => req.in.includes(p.player_id))).map((p) => ({ ...p, status: null, availability: Math.min(p.availability, 0.85) }));
    const after = [...pool.filter((p) => !req.out.includes(p.id)), ...incoming];
    const predicted = after.filter((p) => p.hasPrediction && p.status !== "Out").length;
    if (predicted < LIMITS.min_rotation) throw { status: 422, detail: `This trade leaves ${predicted} players with a prediction. A plan needs ${LIMITS.min_rotation}.` };
    const locksFor = (ps: typeof pool) => Object.fromEntries(ps.filter((p) => p.status === "Out").map((p) => [p.id, "out" as const]));
    const base = { profile: req.profile, rho: 0.04, threshold: 0.5, seeds: 1 as const };
    const before = solve({ ...base, pool, locks: locksFor(pool) }, false);
    const afterPlan = solve({ ...base, pool: after, locks: locksFor(after) }, false);
    const change = (afterPlan.plan?.objective ?? 0) - (before.plan?.objective ?? 0);
    return { before, after: afterPlan, value_change: Math.round(change * 100) / 100 };
  }, { delay: 700 });

// GET /players/roles?season_start=
export const getPlayerRoles = (seasonStart: number) =>
  respond<PlayerRoles>(() => {
    if (seasonStart !== SEASON_START) throw { status: 404, detail: `No roles for season ${seasonStart}.` };
    return playerRoles();
  }, { empty: () => ({ roles: [], players: [] }) });

// GET /data/catalogue
export const getCatalogue = () => respond<CatalogueSource[]>(data.catalogue, { empty: () => [] });

// Proposed: the spec says the data routes report the injury audit but names no route or shape.
export const getInjuryAudit = () => respond<InjuryAudit[]>(data.injuryAudit, { empty: () => [] });

// GET /data/{kind}
export const getTables = (kind: string) => respond<Table[]>(() => data.tables(kind), { empty: () => [] });

// GET /data/{kind}/{name}/summary
export const getTableSummary = (kind: string, name: string) => respond<TableSummary>(() => data.summary(kind, name));

// GET /data/{kind}/{name}/rows?limit=&offset=
export const getTableRows = (kind: string, name: string, limit = 50, offset = 0) =>
  respond<TablePage>(() => data.page(kind, name, limit, offset));

// Proposed: GET /season/{team_id}/games/{game_id}/review?plan=. The plan the coach played (or the
// balanced plan for a game played before this session), set against the real coach two ways: with the
// plan value (our own objective, the plan wins by construction) and with the real output of the game.
export const getGameReview = (teamId: string, gameId: string, request: PlanScoreRequest | null) =>
  respond<GameReview>(() => {
    checkTeam(teamId);
    const game = gameOrThrow(gameId);
    const players = gamePlayers(game, "us").players;
    const pool = poolFrom(players);
    const outLocks = Object.fromEntries(players.filter((p) => p.status === "Out").map((p) => [p.player_id, "out" as const]));
    const req = request ?? { locks: outLocks, profile: "balanced" as const, max_rotation: LIMITS.max_rotation };
    const plan = solve({ pool, locks: req.locks, profile: req.profile, rho: 0.04, threshold: 0.5, seeds: 1, max_rotation: req.max_rotation, caps: req.caps }, false);
    const real = Object.values(PLAYERS)
      .map((p) => {
        const g = p.games.find((x) => x.game_id === gameId && x.team_id === BOS);
        return g && g.minutes > 0 ? { player_id: p.id, minutes: Math.round(g.minutes * 10) / 10, started: g.start, points: g.points, rebounds: g.rebounds, assists: g.assists } : null;
      })
      .filter((x): x is NonNullable<typeof x> => x !== null)
      .sort((a, b) => b.minutes - a.minutes);
    // Real output per minute of each player in this game, on the plan's weights (league rate = 1).
    const w = profileWeights(req.profile);
    const rate = new Map(real.map((r) => [r.player_id, (w.points * r.points / LEAGUE_RATE.points + w.rebounds * r.rebounds / LEAGUE_RATE.rebounds + w.assists * r.assists / LEAGUE_RATE.assists) / r.minutes]));
    const realMinutes = real.reduce((a, r) => a + r.minutes, 0);
    // Plan minutes of a player who did not play go to the plan's other players in proportion, the way
    // the real side is scaled to 240: no credit for a guess, no penalty for an empty seat.
    const planMinutes = plan.plan?.minutes ?? [];
    const playedMinutes = planMinutes.filter((m) => rate.has(m.player_id)).reduce((a, m) => a + m.minutes, 0);
    const planOutput = (planMinutes.reduce((a, m) => a + m.minutes * (rate.get(m.player_id) ?? 0), 0) * 240) / Math.max(1, playedMinutes);
    const realOutput = (real.reduce((a, r) => a + r.minutes * (rate.get(r.player_id) ?? 0), 0) * 240) / Math.max(1, realMinutes);
    const r1 = (x: number) => Math.round(x * 10) / 10;
    return {
      game_id: gameId,
      overtime: !!game.overtime,
      plan,
      profile: req.profile,
      real_minutes: real.map(({ player_id, minutes, started }) => ({ player_id, minutes, started })),
      plan_value: plan.plan?.objective ?? 0,
      real_value: valueOfMinutes(pool, req.profile, 0.04, new Map(real.map((r) => [r.player_id, r.minutes]))),
      output: {
        plan: r1(planOutput),
        real: r1(realOutput),
        guessed_minutes: (plan.plan?.minutes ?? []).filter((m) => !rate.has(m.player_id)).reduce((a, m) => a + m.minutes, 0),
      },
    };
  }, { delay: 500 });
