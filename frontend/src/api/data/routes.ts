// Real data routes: no algorithm. They read the tables.
import { getJson, getKept, postJson, query, thenForget } from "../client";
import type { BoxScore, CatalogueSource, PlayerHistory, Health, InjuryAudit, ModelVersion, Table, TablePage, TableSummary, TeamRoster, TeamSeason } from "./types";

// Real data. Pages: Home (Models card), header chip.
// GET /health
export const getHealth = () => getJson<Health>("/health");

// Real data. Pages: Home, Season (Results), header chip.
// GET /season/{team_id}/games
export const getSeasonGames = (teamId: string) => getKept<TeamSeason>(`/season/${teamId}/games`);

// Real data. Page: Season (Roster).
// GET /season/{team_id}/roster?before=
export const getRoster = (teamId: string, before: string) => getKept<TeamRoster>(`/season/${teamId}/roster${query({ before })}`);

// Real data. Page: Player (from the Season roster).
// GET /season/{team_id}/players/{player_id}?before=&season=   (season: an earlier season start, default the replay season)
export const getPlayerHistory = (teamId: string, playerId: string, before: string, season?: number) =>
  getKept<PlayerHistory>(`/season/${teamId}/players/${playerId}${query({ before, season })}`);

// Real data. Page: Look back.
// GET /season/{team_id}/games/{game_id}/box-score
export const getBoxScore = (teamId: string, gameId: string) => getKept<BoxScore>(`/season/${teamId}/games/${gameId}/box-score`);

// Linear regression and ridge: the active version of each model, with its evidence. Page: Models.
// GET /training/models
export const getModels = () => getJson<ModelVersion[]>("/training/models");

// Linear regression and ridge: all versions of one model, newest first. Page: Models (Versions).
// GET /training/models/{name}/versions
export const getModelVersions = (name: string) => getJson<ModelVersion[]>(`/training/models/${name}/versions`);

// Linear regression and ridge: trains a new version, not active. Page: Models (Versions).
// POST /training/models/{name}
export const postTrainVersion = (name: string) => postJson<ModelVersion>(`/training/models/${name}`, {});

// Linear regression and ridge: makes a version the active one. Page: Models (Versions).
// POST /training/models/{name}/versions/{version}/activate
export const postActivateVersion = (name: string, version: number) =>
  thenForget(postJson<ModelVersion>(`/training/models/${name}/versions/${version}/activate`, {}));

// Real data. Page: Data (Catalogue).
// GET /data/catalogue
export const getCatalogue = () => getKept<CatalogueSource[]>("/data/catalogue");

// Real data. Page: Data.
// GET /data/injury-audit
export const getInjuryAudit = () => getKept<InjuryAudit[]>("/data/injury-audit");

// Real data. Page: Data (Raw, Processed, Features).
// GET /data/{kind}
export const getTables = (kind: string) => getKept<Table[]>(`/data/${kind}`);

// Real data. Page: Data (Raw, Processed, Features).
// GET /data/{kind}/{name}/summary
export const getTableSummary = (kind: string, name: string) => getKept<TableSummary>(`/data/${kind}/${name}/summary`);

// Real data. Page: Data (Raw, Processed, Features).
// GET /data/{kind}/{name}/rows?limit=&offset=
export const getTableRows = (kind: string, name: string, limit = 50, offset = 0) =>
  getKept<TablePage>(`/data/${kind}/${name}/rows${query({ limit, offset })}`);
