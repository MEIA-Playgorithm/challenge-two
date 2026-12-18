// Real facts from data/csv/, extracted by scripts/extract_data.py. Nothing in here is invented.
import careersJson from "../../data/careers.json";
import catalogueJson from "../../data/catalogue.json";
import injuriesJson from "../../data/injuries.json";
import leagueJson from "../../data/league.json";
import playersJson from "../../data/players.json";
import seasonJson from "../../data/season.json";
import type { InjuryAudit, SeasonGame } from "../index";

export type LogRow = {
  game_id: string;
  date: string;
  team_id: string;
  start: boolean;
  minutes: number;
  points: number;
  rebounds: number;
  assists: number;
};

export type PlayerFacts = { id: string; name: string; position: string | null; birth: string | null; games: LogRow[] };

export type ReportEntry = { player_id: string | null; name: string; status: string; reason: string };
export type Report = { report_time: string; players: ReportEntry[] };

type RawPlayer = { name: string; position: string | null; birth: string | null; games: (string | number)[][] };

export const BOS = seasonJson.team_id;
export const DEMO_GAME_ID = seasonJson.demo_game_id;
export const SEASON_START = seasonJson.season_start;
export const TEAMS: Record<string, { city: string; name: string; abbr: string }> = seasonJson.teams;
export const GAMES: SeasonGame[] = seasonJson.games;

export const PLAYERS: Record<string, PlayerFacts> = Object.fromEntries(
  Object.entries(playersJson as Record<string, RawPlayer>).map(([id, p]) => [
    id,
    {
      id,
      name: p.name,
      position: p.position,
      birth: p.birth,
      games: p.games.map((g) => ({
        game_id: String(g[0]),
        date: String(g[1]),
        team_id: String(g[2]),
        start: g[3] === 1,
        minutes: Number(g[4]),
        points: Number(g[5]),
        rebounds: Number(g[6]),
        assists: Number(g[7]),
      })),
    },
  ]),
);

export type LeagueGame = { id: string; date: string; home: string; away: string; hs: number; as: number };
export const LEAGUE: LeagueGame[] = (leagueJson as (string | number)[][]).map((g) => ({
  id: String(g[0]),
  date: String(g[1]),
  home: String(g[2]),
  away: String(g[3]),
  hs: Number(g[4]),
  as: Number(g[5]),
}));

// Regular season totals per season and team before 2025-26:
// [season_start, team_id, games, minutes, points, rebounds, assists, fgm, fga, 3pm, 3pa, plus_minus]
export const CAREERS = careersJson as unknown as Record<string, [number, string, ...number[]][]>;

// Every regular season game of the same players before 2025-26, per player and season, for the season picker
// of the player page. Loaded only when that page asks for an earlier season (a separate chunk of about 150 KB).
// [game_id, date, team_id, opponent_id, home, team_score, opponent_score, start, played, minutes, points, rebounds, assists]
export type GameLogRow = [string, string, string, string, number | null, number | null, number | null, number, number, number, number, number, number];
export const loadGameLogs = () =>
  import("../../data/game_logs.json").then((m) => m.default as unknown as Record<string, Record<string, GameLogRow[]>>);

export const INJURIES = injuriesJson as Record<string, Record<string, Report>>;

export const CATALOGUE = catalogueJson as {
  sources: {
    name: string;
    size_bytes: number;
    files: { path: string; size_bytes: number; column_count: number; columns: string[] }[];
  }[];
  injury_audit: InjuryAudit[];
};

export function gameById(id: string): SeasonGame | undefined {
  return GAMES.find((g) => g.game_id === id);
}

export function addDays(date: string, days: number): string {
  const d = new Date(`${date}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export function daysBetween(a: string, b: string): number {
  return Math.round((Date.parse(`${b}T12:00:00Z`) - Date.parse(`${a}T12:00:00Z`)) / 86_400_000);
}
