// Data view: the catalogue and injury audit are real counts from data/csv/. Table rows are real for
// the processed tables that the prototype extracted, and absent for raw tables.
import type { CatalogueSource, Table, TablePage, TableSummary } from "../index";
import { CATALOGUE, GAMES, LEAGUE, PLAYERS } from "./facts";
import { winChance } from "./predict";

const TABLE_OF: Record<string, string> = {
  "kaggle_eoinamoore_historical_nba/Games.csv": "games",
  "kaggle_eoinamoore_historical_nba/TeamStatistics.csv": "team_games",
  "kaggle_eoinamoore_historical_nba/PlayerStatistics.csv": "player_games",
};

export function catalogue(): CatalogueSource[] {
  return CATALOGUE.sources.map((s) => ({
    name: s.name,
    size_bytes: s.size_bytes,
    files: s.files.map((f) => ({ path: f.path, size_bytes: f.size_bytes, column_count: f.column_count, table: TABLE_OF[f.path] ?? null })),
  }));
}

export const injuryAudit = () => CATALOGUE.injury_audit;

type Rows = { columns: { name: string; dtype: string }[]; rows: (string | number | boolean | null)[][] };

function processed(name: string): Rows | null {
  if (name === "games") {
    return {
      columns: [
        { name: "game_id", dtype: "string" }, { name: "date", dtype: "date" }, { name: "home_team_id", dtype: "string" },
        { name: "away_team_id", dtype: "string" }, { name: "home_score", dtype: "int64" }, { name: "away_score", dtype: "int64" },
      ],
      rows: LEAGUE.map((g) => [g.id, g.date, g.home, g.away, g.hs, g.as]),
    };
  }
  if (name === "player_games") {
    return {
      columns: [
        { name: "game_id", dtype: "string" }, { name: "date", dtype: "date" }, { name: "player_id", dtype: "string" },
        { name: "name", dtype: "string" }, { name: "team_id", dtype: "string" }, { name: "starter", dtype: "bool" },
        { name: "minutes", dtype: "float64" }, { name: "points", dtype: "int64" }, { name: "rebounds", dtype: "int64" }, { name: "assists", dtype: "int64" },
      ],
      rows: Object.values(PLAYERS)
        .flatMap((p) => p.games.map((g) => [g.game_id, g.date, p.id, p.name, g.team_id, g.start, g.minutes, g.points, g.rebounds, g.assists]))
        .sort((a, b) => String(a[1]).localeCompare(String(b[1]))),
    };
  }
  return null;
}

function features(name: string): Rows | null {
  if (name !== "game_features") return null;
  const cols = ["home", "margin_rating_team", "margin_rating_opponent", "missing_production_team", "missing_production_opponent", "rest_difference"];
  return {
    columns: [{ name: "game_id", dtype: "string" }, { name: "date", dtype: "date" }, ...cols.map((c) => ({ name: `${c} (log odds)`, dtype: "float64" }))],
    rows: GAMES.map((g) => {
      const w = winChance(g);
      const all = new Map(w.drivers.map((d) => [d.feature, d.log_odds]));
      return [g.game_id, g.date, ...cols.map((c) => (all.has(c) ? Math.round((all.get(c) ?? 0) * 1000) / 1000 : null))];
    }),
  };
}

function raw(name: string): Rows | null {
  const file = CATALOGUE.sources.flatMap((s) => s.files).find((f) => f.path === name);
  return file ? { columns: file.columns.map((c) => ({ name: c, dtype: "unknown" })), rows: [] } : null;
}

function find(kind: string, name: string) {
  const r = kind === "raw" ? raw(name) : kind === "processed" ? processed(name) : kind === "features" ? features(name) : null;
  if (!r) throw { status: 404, detail: `Unknown table ${kind}/${name}` };
  return r;
}

export function tables(kind: string): Table[] {
  if (kind === "raw") return CATALOGUE.sources.flatMap((s) => s.files.map((f) => ({ name: f.path, file: f.path, columns: f.columns.map((c) => ({ name: c, dtype: "unknown" })) })));
  if (kind === "processed") return ["games", "player_games"].map((n) => ({ name: n, columns: find(kind, n).columns }));
  if (kind === "features") return [{ name: "game_features", columns: find(kind, "game_features").columns }];
  throw { status: 404, detail: `Unknown kind ${kind}. Use raw, processed or features.` };
}

export function summary(kind: string, name: string): TableSummary {
  const r = find(kind, name);
  return {
    name,
    row_count: r.rows.length,
    file: kind === "raw" ? name : undefined,
    columns: r.columns.map((c, i) => {
      const missing = r.rows.filter((row) => row[i] === null || row[i] === "").length;
      return { ...c, missing_count: missing, missing_share: r.rows.length ? missing / r.rows.length : 0 };
    }),
  };
}

export function page(kind: string, name: string, limit: number, offset: number): TablePage {
  if (limit < 1 || limit > 500) throw { status: 422, detail: "limit must be between 1 and 500" };
  const r = find(kind, name);
  return { name, total: r.rows.length, limit, offset, columns: r.columns.map((c) => c.name), rows: r.rows.slice(offset, offset + limit) };
}

