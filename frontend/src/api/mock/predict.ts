// Mock prediction models. The inputs are real (box scores, results, injury reports before the game);
// the formulas are simple stand-ins for the trained models, so every number stays consistent.
import type {
  Driver,
  ExpectedWins,
  GameBoxScore,
  GamePlayer,
  GamePlayers,
  PlayerHistory,
  PredictionErrors,
  SeasonGame,
  TeamRoster,
  WinChance,
} from "../index";
import {
  BOS,
  CAREERS,
  DEMO_GAME_ID,
  GAMES,
  INJURIES,
  LEAGUE,
  PLAYERS,
  SEASON_START,
  TEAMS,
  addDays,
  daysBetween,
  gameById,
  type GameLogRow,
  type LogRow,
  type PlayerFacts,
  type ReportEntry,
} from "./facts";
import { mulberry32, normal } from "./rng";

export const WIN_TECHNIQUE = "Linear regression on the margin (mock)";
export const PLAYER_TECHNIQUE = "Ridge regression (mock)";

// League averages per minute over the training seasons (assumed): used to normalise rates.
export const LEAGUE_RATE = { points: 0.467, rebounds: 0.186, assists: 0.108 };

const STATUS_CHANCE: Record<string, number> = {
  Out: 0.02,
  Doubtful: 0.22,
  Questionable: 0.55,
  Probable: 0.86,
  Available: 0.93,
};

const mean = (xs: number[]) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 0);
const sd = (xs: number[]) => {
  const m = mean(xs);
  return Math.sqrt(mean(xs.map((x) => (x - m) ** 2)));
};
const round1 = (x: number) => Math.round(x * 10) / 10;
const clamp = (x: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, x));
const sigmoid = (x: number) => 1 / (1 + Math.exp(-x));

export function cutoffFor(date: string): string {
  return `${date}T00:00:00-05:00`;
}

export function reportFor(gameId: string, teamId: string) {
  return INJURIES[gameId]?.[teamId] ?? null;
}

function teamOfGame(game: SeasonGame, side: "us" | "them") {
  return side === "us" ? BOS : game.opponent_id;
}

// Membership events: each game, plus a move to the new team the day after the last game for the old one.
// shortcut: the move date comes from the box scores, the real backend needs a transactions source.
function memberships(p: PlayerFacts): { date: string; team: string; moved_from?: string }[] {
  const events: { date: string; team: string; moved_from?: string }[] = [];
  p.games.forEach((g, i) => {
    const prev = p.games[i - 1];
    if (prev && prev.team_id !== g.team_id) {
      events.push({ date: addDays(prev.date, 1), team: g.team_id, moved_from: prev.team_id });
    }
    events.push({ date: g.date, team: g.team_id });
  });
  return events;
}

export function playerList(teamId: string, date: string, gameId: string) {
  const report = reportFor(gameId, teamId);
  const out: { facts: PlayerFacts | null; entry: ReportEntry | null; note: string | null; name: string }[] = [];
  const seen = new Set<string>();
  for (const p of Object.values(PLAYERS)) {
    const before = memberships(p).filter((e) => e.date < date);
    const last = before[before.length - 1];
    if (!last || last.team !== teamId || daysBetween(last.date, date) > 30) continue;
    const gamesForTeam = p.games.filter((g) => g.team_id === teamId && g.date < date).length;
    const movedFrom = [...before].reverse().find((e) => e.moved_from)?.moved_from;
    const note =
      movedFrom && gamesForTeam === 0
        ? `Joined from ${TEAMS[movedFrom]?.name ?? movedFrom}. History from there is kept.`
        : null;
    seen.add(p.id);
    out.push({ facts: p, entry: report?.players.find((e) => e.player_id === p.id) ?? null, note, name: p.name });
  }
  for (const entry of report?.players ?? []) {
    if (entry.player_id && seen.has(entry.player_id)) continue;
    const facts = entry.player_id ? (PLAYERS[entry.player_id] ?? null) : null;
    const [last, first] = entry.name.split(", ");
    out.push({ facts, entry, note: "Added from the injury report", name: facts?.name ?? `${first ?? ""} ${last ?? ""}`.trim() });
    if (entry.player_id) seen.add(entry.player_id);
  }
  return { players: out, report };
}

function primaryPosition(pos: string | null): string {
  if (!pos) return "F";
  return pos.split("").join("-");
}

function production(points: number, rebounds: number, assists: number) {
  return points + rebounds + assists;
}

export type Prediction = {
  minutes: number;
  points: number;
  rebounds: number;
  assists: number;
  sd: { minutes: number; points: number; rebounds: number; assists: number };
  source: "model" | "average";
  played: LogRow[];
};

export function predictPlayer(p: PlayerFacts, date: string): Prediction | null {
  const played = p.games.filter((g) => g.date < date && g.minutes > 0);
  if (played.length === 0) return null;
  const last10 = played.slice(-10);
  const model = played.length >= 5;
  const blend = (k: "minutes" | "points" | "rebounds" | "assists") => {
    const recent = mean(last10.map((g) => g[k]));
    return model ? 0.65 * recent + 0.35 * mean(played.map((g) => g[k])) : recent;
  };
  const spread = (k: "minutes" | "points" | "rebounds" | "assists") =>
    Math.max(k === "minutes" ? 3 : 1, sd(last10.map((g) => g[k])));
  return {
    minutes: blend("minutes"),
    points: blend("points"),
    rebounds: blend("rebounds"),
    assists: blend("assists"),
    sd: { minutes: spread("minutes"), points: spread("points"), rebounds: spread("rebounds"), assists: spread("assists") },
    source: model ? "model" : "average",
    played,
  };
}

function teamGameDates(teamId: string, before: string): string[] {
  return LEAGUE.filter((g) => g.date < before && (g.home === teamId || g.away === teamId)).map((g) => g.date);
}

function availability(p: PlayerFacts | null, teamId: string, date: string, entry: ReportEntry | null): number {
  if (entry && STATUS_CHANCE[entry.status] !== undefined) return STATUS_CHANCE[entry.status] ?? 0.9;
  if (!p) return 0.5;
  const joined = p.games.find((g) => g.team_id === teamId)?.date;
  if (!joined || joined >= date) return 0.85; // first game with the new team
  const dates = teamGameDates(teamId, date).filter((d) => d >= joined).slice(-10);
  const playedDates = new Set(p.games.filter((g) => g.minutes > 0).map((g) => g.date));
  const share = dates.filter((d) => playedDates.has(d)).length / Math.max(1, dates.length);
  return clamp(0.08 + 0.9 * share, 0.08, 0.97);
}

export function valuePerMinute(pred: Prediction, weights: { points: number; rebounds: number; assists: number }, avail: number) {
  if (pred.minutes <= 0) return 0;
  const rate = (k: "points" | "rebounds" | "assists") => pred[k] / pred.minutes / LEAGUE_RATE[k];
  return (weights.points * rate("points") + weights.rebounds * rate("rebounds") + weights.assists * rate("assists")) * avail;
}

export function roleOf(pred: Prediction | null, position: string | null): string | null {
  if (!pred || pred.minutes < 4) return null;
  const per36 = (x: number) => (x / pred.minutes) * 36;
  const [pts, reb, ast] = [per36(pred.points), per36(pred.rebounds), per36(pred.assists)];
  if (ast >= 5.5) return "Creator";
  if (reb >= 9.5 || position?.includes("C")) return "Interior big";
  if (pts >= 19) return "Scoring wing";
  return "Connector";
}

function fatigueOf(p: PlayerFacts, date: string) {
  const prior = p.games.filter((g) => g.date < date && g.minutes > 0);
  const last = prior[prior.length - 1];
  const recent = prior.slice(-3).filter((g) => daysBetween(g.date, date) <= 7);
  const minutes = recent.reduce((a, g) => a + g.minutes, 0);
  const days = last ? daysBetween(last.date, date) : null;
  return { fatigue: round1(minutes / 100), tired: days === 1 || minutes >= 100, days };
}

export function gamePlayers(game: SeasonGame, side: "us" | "them"): GamePlayers {
  const teamId = teamOfGame(game, side);
  const { players, report } = playerList(teamId, game.date, game.game_id);
  const balanced = { points: 1 / 3, rebounds: 1 / 3, assists: 1 / 3 };
  const rows: GamePlayer[] = players.map(({ facts, entry, note, name }) => {
    const pred = facts ? predictPlayer(facts, game.date) : null;
    const avail = availability(facts, teamId, game.date, entry);
    const fat = facts ? fatigueOf(facts, game.date) : { fatigue: 0, days: null };
    const season = pred?.played ?? [];
    const age = facts?.birth ? Math.floor(daysBetween(facts.birth, game.date) / 365.25) : null;
    const prod = (gs: LogRow[]) => mean(gs.map((g) => production(g.points, g.rebounds, g.assists)));
    const range = (v: number, s: number) => ({ value: round1(v), low: round1(Math.max(0, v - 1.28 * s)), high: round1(v + 1.28 * s) });
    return {
      player_id: facts?.id ?? entry?.player_id ?? name,
      name,
      position: primaryPosition(facts?.position ?? null),
      age,
      minutes: season.length ? round1(mean(season.map((g) => g.minutes))) : null,
      points: season.length ? round1(mean(season.map((g) => g.points))) : null,
      rebounds: season.length ? round1(mean(season.map((g) => g.rebounds))) : null,
      assists: season.length ? round1(mean(season.map((g) => g.assists))) : null,
      fatigue: fat.fatigue,
      days_since_last_game: fat.days,
      form: season.length ? round1(prod(season.slice(-5)) / Math.max(1, prod(season))) : 1,
      availability: Math.round(avail * 100) / 100,
      prediction: pred ? { points: round1(pred.points), rebounds: round1(pred.rebounds), assists: round1(pred.assists), source: pred.source } : null,
      spread: pred ? { points: round1(pred.sd.points), rebounds: round1(pred.sd.rebounds), assists: round1(pred.sd.assists) } : null,
      status: entry?.status ?? null,
      status_reason: entry?.reason ?? null,
      cutoff: cutoffFor(game.date),
      minutes_prediction: pred ? range(pred.minutes, pred.sd.minutes) : null,
      ranges: pred
        ? { points: range(pred.points, pred.sd.points), rebounds: range(pred.rebounds, pred.sd.rebounds), assists: range(pred.assists, pred.sd.assists) }
        : null,
      value_per_minute: pred ? Math.round(valuePerMinute(pred, balanced, avail) * 1000) / 1000 : null,
      role: roleOf(pred, facts?.position ?? null),
      note,
    };
  });
  rows.sort((a, b) => (b.minutes_prediction?.value ?? -1) * b.availability - (a.minutes_prediction?.value ?? -1) * a.availability);
  return { game_id: game.game_id, team_id: teamId, date: game.date, technique: PLAYER_TECHNIQUE, players: rows, report_time: report?.report_time ?? null };
}

// Win model

function marginRating(teamId: string, date: string) {
  const margins = LEAGUE.filter((g) => g.date < date && (g.home === teamId || g.away === teamId)).map((g) =>
    g.home === teamId ? g.hs - g.as : g.as - g.hs,
  );
  return { value: (mean(margins) * margins.length) / (margins.length + 8), games: margins.length };
}

function restDays(teamId: string, date: string) {
  const dates = teamGameDates(teamId, date);
  const last = dates[dates.length - 1];
  return last ? Math.min(4, daysBetween(last, date)) : 4;
}

function missingProduction(teamId: string, game: SeasonGame) {
  const report = reportFor(game.game_id, teamId);
  if (!report) return { share: 0, names: [] as string[], report: false };
  const { players } = playerList(teamId, game.date, game.game_id);
  let total = 0;
  let missing = 0;
  const names: string[] = [];
  for (const { facts, entry, name } of players) {
    const pred = facts ? predictPlayer(facts, game.date) : null;
    const prod = pred ? production(pred.points, pred.rebounds, pred.assists) : 0;
    total += prod;
    const weight = entry?.status === "Out" ? 1 : entry?.status === "Doubtful" ? 0.75 : 0;
    if (weight > 0) {
      missing += weight * prod;
      if (prod > 0) names.push(name.split(" ").slice(-1)[0] ?? name);
    }
  }
  return { share: total ? missing / total : 0, names, report: true };
}

// The weights of the mock margin model, in points of margin. MARGIN_SIGMA is the spread of the margin errors.
const W = { intercept: -0.35, home: 2.1, rating: 0.46, missing: -17, rest: 0.42 };
export const MARGIN_SIGMA = 12.5;

// The chance that a normal value is below x (Abramowitz and Stegun 7.1.26, error under 2e-7).
export function normalCdf(x: number): number {
  const z = Math.abs(x) / Math.SQRT2;
  const t = 1 / (1 + 0.3275911 * z);
  const erf = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-z * z);
  return x >= 0 ? (1 + erf) / 2 : (1 - erf) / 2;
}

// ratingsAsOf freezes the margin ratings at an earlier date (the replay point), so a later game reads
// no result after it. Rest and home come from the published schedule, which is known in advance.
export function winChance(game: SeasonGame, withInjuries = true, ratingsAsOf?: string): WinChance {
  const us = BOS;
  const them = game.opponent_id;
  const abbr = (id: string) => TEAMS[id]?.city ?? id;
  const rUs = marginRating(us, ratingsAsOf ?? game.date);
  const rThem = marginRating(them, ratingsAsOf ?? game.date);
  const mUs = withInjuries ? missingProduction(us, game) : { share: 0, names: [], report: false };
  const mThem = withInjuries ? missingProduction(them, game) : { share: 0, names: [], report: false };
  const rest = clamp(restDays(us, game.date) - restDays(them, game.date), -3, 3);
  const signed = (x: number) => (x >= 0 ? `+${x.toFixed(1)}` : x.toFixed(1));
  const drivers: Driver[] = [
    { feature: "home", label: game.home ? `${abbr(us)} at home` : `${abbr(us)} on the road`, points: W.home * (game.home ? 1 : -1) },
    { feature: "margin_rating_team", label: `${abbr(us)} margin rating ${signed(rUs.value)} points per game`, points: W.rating * rUs.value },
    { feature: "margin_rating_opponent", label: `${abbr(them)} margin rating ${signed(rThem.value)} points per game`, points: -W.rating * rThem.value },
    {
      feature: "missing_production_team",
      label: mUs.report
        ? `${abbr(us)} players Out: ${Math.round(mUs.share * 100)}% of production${mUs.names.length ? ` (${mUs.names.join(", ")})` : ""}`
        : `${abbr(us)}: no injury report`,
      points: W.missing * mUs.share,
    },
    {
      feature: "missing_production_opponent",
      label: mThem.report
        ? `${abbr(them)} players Out: ${Math.round(mThem.share * 100)}% of production${mThem.names.length ? ` (${mThem.names.join(", ")})` : ""}`
        : `${abbr(them)}: no injury report in prototype data`,
      points: -W.missing * mThem.share,
    },
    { feature: "rest_difference", label: `Rest: ${rest >= 0 ? "+" : ""}${rest} days against ${abbr(them)}`, points: W.rest * rest },
  ];
  const margin = W.intercept + drivers.reduce((a, d) => a + d.points, 0);
  const top = [...drivers].sort((a, b) => Math.abs(b.points) - Math.abs(a.points)).slice(0, 5);
  return {
    game_id: game.game_id,
    home: game.home,
    win_probability: Math.round(normalCdf(margin / MARGIN_SIGMA) * 1000) / 1000,
    margin,
    sigma: MARGIN_SIGMA,
    technique: WIN_TECHNIQUE,
    cutoff: cutoffFor(game.date),
    drivers: top,
    intercept: margin - top.reduce((a, d) => a + d.points, 0),
  };
}

// Season level

export function roster(before: string): TeamRoster {
  const players = Object.values(PLAYERS)
    .map((p) => {
      const gs = p.games.filter((g) => g.team_id === BOS && g.date < before && g.minutes > 0);
      if (!gs.length) return null;
      return {
        player_id: p.id,
        name: p.name,
        position: p.position ? primaryPosition(p.position) : null,
        games: gs.length,
        starts: gs.filter((g) => g.start).length,
        minutes: round1(mean(gs.map((g) => g.minutes))),
        points: round1(mean(gs.map((g) => g.points))),
        rebounds: round1(mean(gs.map((g) => g.rebounds))),
        assists: round1(mean(gs.map((g) => g.assists))),
        last_game_date: gs[gs.length - 1]?.date ?? before,
      };
    })
    .filter((p): p is NonNullable<typeof p> => p !== null)
    .sort((a, b) => b.minutes - a.minutes);
  return { season_start: SEASON_START, team_id: BOS, before, players };
}

const LEAGUE_BY_ID = new Map(LEAGUE.map((g) => [g.id, g]));

export function playerHistory(playerId: string, before: string, season: number = SEASON_START, logs: Record<string, GameLogRow[]> = {}): PlayerHistory {
  const p = PLAYERS[playerId];
  if (!p) throw { status: 404, detail: `Player ${playerId} is not in the prototype data.` };
  const earlier = season < SEASON_START;
  const games = earlier
    ? (logs[String(season)] ?? []).map(([game_id, date, team_id, opponent_id, home, ts, os, start, played, minutes, points, rebounds, assists]) => ({
        game_id,
        date,
        team_id,
        opponent_id: opponent_id || null,
        home: home === null ? null : home === 1,
        team_score: ts,
        opponent_score: os,
        start: start === 1,
        played: played === 1,
        minutes,
        points,
        rebounds,
        assists,
      }))
    : p.games
    .filter((g) => g.date < before)
    .map((g) => {
      const lg = LEAGUE_BY_ID.get(g.game_id);
      const home = lg ? lg.home === g.team_id : null;
      return {
        game_id: g.game_id,
        date: g.date,
        team_id: g.team_id,
        opponent_id: lg ? (home ? lg.away : lg.home) : null,
        home,
        team_score: lg ? (home ? lg.hs : lg.as) : null,
        opponent_score: lg ? (home ? lg.as : lg.hs) : null,
        start: g.start,
        played: g.minutes > 0,
        minutes: g.minutes,
        points: g.points,
        rebounds: g.rebounds,
        assists: g.assists,
      };
    });
  const seasons = (CAREERS[playerId] ?? []).map(([season, team, ...n]) => {
    const [gp, min, pts, reb, ast, fgm, fga, tpm, tpa, pm] = n as number[];
    const per = (x: number) => round1(x / Math.max(1, gp!));
    return {
      season_start: season,
      team_id: team,
      games: gp!,
      minutes: per(min!),
      points: per(pts!),
      rebounds: per(reb!),
      assists: per(ast!),
      fg_pct: fga ? fgm! / fga : null,
      three_pct: tpa ? tpm! / tpa : null,
      plus_minus: per(pm!),
    };
  });
  // The prototype has the injury reports of 2025-26 only.
  const reports = earlier ? [] : GAMES.filter((g) => g.date < before || g.date === before)
    .flatMap((g) => {
      const e = INJURIES[g.game_id]?.[BOS]?.players.find((x) => x.player_id === playerId);
      return e ? [{ game_id: g.game_id, date: g.date, status: e.status, reason: e.reason }] : [];
    });
  return {
    player_id: p.id,
    name: p.name,
    position: p.position ? primaryPosition(p.position) : null,
    birth: p.birth,
    age: p.birth ? Math.floor(daysBetween(p.birth, before) / 365.25) : null,
    before,
    season_start: season,
    games,
    seasons,
    reports,
  };
}

export function boxScore(gameId: string, teamId: string): GameBoxScore {
  const players = Object.values(PLAYERS)
    .map((p) => {
      const g = p.games.find((x) => x.game_id === gameId && x.team_id === teamId);
      return g ? { player_id: p.id, name: p.name, played: g.minutes > 0, minutes: g.minutes, points: g.points, rebounds: g.rebounds, assists: g.assists } : null;
    })
    .filter((p): p is NonNullable<typeof p> => p !== null)
    .sort((a, b) => b.minutes - a.minutes);
  return { game_id: gameId, team_id: teamId, players };
}

export function predictionErrors(played: number): PredictionErrors {
  const games = GAMES.slice(0, played).map((game) => {
    const wc = winChance(game).win_probability;
    const won = game.team_score > game.opponent_score;
    const p = clamp(wc, 1e-6, 1 - 1e-6);
    const gp = gamePlayers(game, "us");
    const box = boxScore(game.game_id, BOS);
    const errs = { points: [] as number[], rebounds: [] as number[], assists: [] as number[] };
    let hits = 0;
    let total = 0;
    let playedCount = 0;
    for (const row of gp.players) {
      const real = box.players.find((b) => b.player_id === row.player_id);
      const didPlay = !!real?.played;
      total += 1;
      if (didPlay) playedCount += 1;
      if ((row.availability >= 0.5) === didPlay) hits += 1;
      if (real?.played && row.prediction) {
        errs.points.push(Math.abs(row.prediction.points - real.points));
        errs.rebounds.push(Math.abs(row.prediction.rebounds - real.rebounds));
        errs.assists.push(Math.abs(row.prediction.assists - real.assists));
      }
    }
    return {
      game_id: game.game_id,
      date: game.date,
      opponent_id: game.opponent_id,
      home: game.home,
      win_chance: wc,
      won,
      correct: wc >= 0.5 === won,
      log_loss: -(won ? Math.log(p) : Math.log(1 - p)),
      brier: (p - (won ? 1 : 0)) ** 2,
      stats: { points: mean(errs.points), rebounds: mean(errs.rebounds), assists: mean(errs.assists), players: errs.points.length },
      availability: { hits, total, played: playedCount },
    };
  });
  return { team_id: BOS, game_result_technique: WIN_TECHNIQUE, player_technique: PLAYER_TECHNIQUE, games };
}

export function expectedWins(played: number, target: number | null): ExpectedWins {
  const start = performance.now();
  const past = GAMES.slice(0, played);
  const future = GAMES.slice(played);
  const winsSoFar = past.filter((g) => g.team_score > g.opponent_score).length;
  const asOf = future[0]?.date ?? addDays(GAMES[GAMES.length - 1]?.date ?? "2026-04-12", 1);
  const games = future.map((g) => {
    // Future games use today's ratings and empty injury features (spec S1).
    const wc = winChance({ ...g, date: asOf }, false).win_probability;
    return { game_id: g.game_id, date: g.date, opponent_id: g.opponent_id, home: g.home, win_chance: wc };
  });
  const SIMS = 10_000;
  const rand = mulberry32(42);
  const counts = new Array<number>(GAMES.length + 1).fill(0);
  const finals: number[] = [];
  for (let s = 0; s < SIMS; s++) {
    const shift = SIGMA * normal(rand);
    let w = winsSoFar;
    for (const g of games) {
      const logit = Math.log(g.win_chance / (1 - g.win_chance)) + shift;
      if (rand() < sigmoid(logit)) w += 1;
    }
    finals.push(w);
    counts[w] = (counts[w] ?? 0) + 1;
  }
  finals.sort((a, b) => a - b);
  const exactMean = winsSoFar + games.reduce((a, g) => a + g.win_chance, 0);
  const simMean = mean(finals);
  const distribution = counts
    .map((c, wins) => ({ wins, exact: c / SIMS, simulated: c / SIMS }))
    .filter((d) => d.simulated > 0);
  return {
    wins_so_far: winsSoFar,
    games_played: played,
    games_left: future.length,
    games,
    mean: Math.round(exactMean * 10) / 10,
    simulated_mean: Math.round(simMean * 10) / 10,
    std: Math.round(sd(finals) * 10) / 10,
    interval: { low: finals[Math.floor(SIMS * 0.05)] ?? winsSoFar, high: finals[Math.floor(SIMS * 0.95)] ?? winsSoFar },
    distribution,
    max_difference: 0,
    simulations: SIMS,
    seed: 42,
    seconds: Math.round((performance.now() - start) / 10) / 100,
    sigma: SIGMA,
    target_probability: target === null ? null : finals.filter((w) => w >= target).length / SIMS,
  };
}

// One random shift of team strength per simulated season (log odds), shared by the 3-game plan.
export const SIGMA = 0.35;

export function isDemoGame(gameId: string) {
  return gameId === DEMO_GAME_ID;
}

export function gameOrThrow(gameId: string) {
  const game = gameById(gameId);
  if (!game) throw { status: 404, detail: `Unknown game ${gameId}` };
  return game;
}
