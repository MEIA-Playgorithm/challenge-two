// Real data routes: no algorithm. They read the tables.
import * as data from "../mock/data";
import { GAMES, SEASON_START, TEAMS, loadGameLogs } from "../mock/facts";
import { playerHistory, roster } from "../mock/predict";
import { activateVersion, activeModels, activeVersion, modelVersions, trainVersion } from "../mock/versions";
import { USE_MOCK } from "../../config";
import { checkTeam, getJson, postJson, previewState, query, respond } from "../client";
import type {
  CatalogueSource,
  PlayerHistory,
  Health,
  InjuryAudit,
  ModelVersion,
  Table,
  TablePage,
  TableSummary,
  TeamRoster,
  TeamSeason,
} from "./types";

// Real data. Pages: Home (Models card), header chip.
// GET /health
export const getHealth = () =>
  USE_MOCK
    ? respond<Health>(() => {
        const offline = previewState() === "offline";
        return {
          status: offline ? "degraded" : "ok",
          version: "prototype",
          services: { ml: true, decisions: !offline, database: true },
          models: { game_result: true, player_minutes: true, player_performance: true },
        };
      }, { delay: 120 })
    : getJson<Health>("/health");

// Real data (runs the data preparation). Page: Data.
// POST /preparation
export const runPreparation = () =>
  USE_MOCK
    ? respond(() => ({ tables: [{ name: "games", rows: 8283 }, { name: "team_games", rows: 16566 }, { name: "player_games", rows: 184_210 }] }), { delay: 900 })
    : postJson<{ tables: { name: string; rows: number }[] }>("/preparation", {});

// Real data. Pages: Home, Season (Results), header chip.
// GET /season/{team_id}/games
export const getSeasonGames = (teamId: string) =>
  USE_MOCK
    ? respond<TeamSeason>(
        () => {
          checkTeam(teamId);
          return { season_start: SEASON_START, team_id: teamId, games: GAMES, teams: TEAMS };
        },
        { empty: () => ({ season_start: SEASON_START, team_id: teamId, games: [], teams: TEAMS }) },
      )
    : getJson<TeamSeason>(`/season/${teamId}/games`);

// Real data. Page: Season (Roster).
// GET /season/{team_id}/roster?before=
export const getRoster = (teamId: string, before: string) =>
  USE_MOCK
    ? respond<TeamRoster>(
        () => {
          checkTeam(teamId);
          return roster(before);
        },
        { empty: () => ({ season_start: SEASON_START, team_id: teamId, before, players: [] }) },
      )
    : getJson<TeamRoster>(`/season/${teamId}/roster${query({ before })}`);

// Real data. Page: Player (from the Season roster).
// GET /season/{team_id}/players/{player_id}?before=&season=   (season: an earlier season start, default the replay season)
export const getPlayerHistory = (teamId: string, playerId: string, before: string, season?: number) =>
  USE_MOCK
    ? (season !== undefined && season < SEASON_START ? loadGameLogs() : Promise.resolve(null)).then((logs) =>
        respond<PlayerHistory>(() => {
          checkTeam(teamId);
          return playerHistory(playerId, before, season ?? SEASON_START, logs?.[playerId] ?? {});
        }),
      )
    : getJson<PlayerHistory>(`/season/${teamId}/players/${playerId}${query({ before, season })}`);

// Linear regression and ridge: the active version of each model. Page: Models.
// GET /training/models
export const getModels = () =>
  USE_MOCK ? respond<ModelVersion[]>(activeModels, { empty: () => [] }) : getJson<ModelVersion[]>("/training/models");

// Linear regression and ridge: the active version of one model. Page: Models.
// GET /training/models/{name}
export const getModel = (name: string) =>
  USE_MOCK ? respond<ModelVersion>(() => activeVersion(name)) : getJson<ModelVersion>(`/training/models/${name}`);

// Linear regression and ridge: all versions of one model, newest first. Page: Models (Versions).
// GET /training/models/{name}/versions
export const getModelVersions = (name: string) =>
  USE_MOCK
    ? respond<ModelVersion[]>(() => modelVersions(name), { empty: () => [] })
    : getJson<ModelVersion[]>(`/training/models/${name}/versions`);

// Linear regression and ridge: trains a new version, not active. Page: Models (Versions).
// POST /training/models/{name}
export const postTrainVersion = (name: string) =>
  USE_MOCK
    ? respond<ModelVersion>(() => trainVersion(name), { delay: 1500 })
    : postJson<ModelVersion>(`/training/models/${name}`, {});

// Linear regression and ridge: makes a version the active one. Page: Models (Versions).
// POST /training/models/{name}/versions/{version}/activate
export const postActivateVersion = (name: string, version: number) =>
  USE_MOCK
    ? respond<ModelVersion>(() => activateVersion(name, version))
    : postJson<ModelVersion>(`/training/models/${name}/versions/${version}/activate`, {});

// Real data. Page: Data (Catalogue).
// GET /data/catalogue
export const getCatalogue = () =>
  USE_MOCK ? respond<CatalogueSource[]>(data.catalogue, { empty: () => [] }) : getJson<CatalogueSource[]>("/data/catalogue");

// Real data. Page: Data.
// Proposed: GET /data/injury-audit. The spec says the data routes report the injury audit but names no route or shape.
export const getInjuryAudit = () =>
  USE_MOCK ? respond<InjuryAudit[]>(data.injuryAudit, { empty: () => [] }) : getJson<InjuryAudit[]>("/data/injury-audit");

// Real data. Page: Data (Raw, Processed, Features).
// GET /data/{kind}
export const getTables = (kind: string) =>
  USE_MOCK ? respond<Table[]>(() => data.tables(kind), { empty: () => [] }) : getJson<Table[]>(`/data/${kind}`);

// Real data. Page: Data (Raw, Processed, Features).
// GET /data/{kind}/{name}/summary
export const getTableSummary = (kind: string, name: string) =>
  USE_MOCK ? respond<TableSummary>(() => data.summary(kind, name)) : getJson<TableSummary>(`/data/${kind}/${name}/summary`);

// Real data. Page: Data (Raw, Processed, Features).
// GET /data/{kind}/{name}/rows?limit=&offset=
export const getTableRows = (kind: string, name: string, limit = 50, offset = 0) =>
  USE_MOCK
    ? respond<TablePage>(() => data.page(kind, name, limit, offset))
    : getJson<TablePage>(`/data/${kind}/${name}/rows${query({ limit, offset })}`);
