import { request } from "./request";
import { routes } from "./routes";

// The raw files, the cleaned tables and the model features. All three have the same routes.
export type TableGroup = "raw" | "processed" | "features";

export type RawTable = { name: string; file: string; columns: { name: string; dtype: string }[] };

export type ColumnSummary = { name: string; dtype: string; missing_count: number; missing_share: number };

export type TableSummary = { name: string; file?: string; row_count: number; columns: ColumnSummary[] };

export type Cell = string | number | null;

export type RowsPage = { name: string; total: number; limit: number; offset: number; columns: string[]; rows: Cell[][] };

export type CatalogueFile = { path: string; size_bytes: number; column_count: number; table: string | null };

export type CatalogueSource = { name: string; size_bytes: number; files: CatalogueFile[] };

export async function getCatalogue(signal?: AbortSignal): Promise<CatalogueSource[]> {
    const response = await request(routes.dataCatalogue, { signal });
    return response.json();
}

export async function getRawTables(signal?: AbortSignal): Promise<RawTable[]> {
    const response = await request(routes.rawTables, { signal });
    return response.json();
}

// The first call for a large file or a new preparation can take several seconds.
export async function getTableSummary(group: TableGroup, name: string, signal?: AbortSignal): Promise<TableSummary> {
    const response = await request(routes.tableSummary(group, name), { signal });
    return response.json();
}

export async function getTableRows(group: TableGroup, name: string, limit: number, offset: number, signal?: AbortSignal): Promise<RowsPage> {
    const response = await request(`${routes.tableRows(group, name)}?limit=${limit}&offset=${offset}`, { signal });
    return response.json();
}
