import type { TableGroup } from "../api/data";
import useTableRows, { rowsPageSize } from "./useTableRows";
import useTableSummary from "./useTableSummary";

type TableGroupInfo = { label: string; options: { value: string; label: string }[]; note?: string; loading: string };

export const tableGroups: Record<TableGroup, TableGroupInfo> = {
    raw: {
        label: "Raw table",
        options: [
            { value: "games", label: "Games" },
            { value: "team_statistics", label: "Team statistics" },
            { value: "player_statistics", label: "Player statistics" },
            { value: "players", label: "Players" },
        ],
        loading: "Reading the file. The first load of a large file can take a while.",
    },
    processed: {
        label: "Processed table",
        options: [
            { value: "games", label: "Games" },
            { value: "team_games", label: "Team games" },
            { value: "player_games", label: "Player games" },
        ],
        note: "Regular season games from 2019-20 to 2025-26, cleaned with the training preparation code.",
        loading: "Preparing the data. The first load can take a minute.",
    },
    features: {
        label: "Feature table",
        options: [
            { value: "game_features", label: "Game features" },
            { value: "player_features", label: "Player features" },
        ],
        note: "The inputs of the models: one row per game, and one row per player per game. Values use only earlier games.",
        loading: "Preparing the data. The first load can take a minute.",
    },
};

// The data of one table tab for the chosen table and page. The page hook holds the choice.
const useTableView = (group: TableGroup, name: string, page: number) => {
    const { summary, error: summaryError } = useTableSummary(group, name);
    const { rows, error: rowsError, loading: rowsLoading } = useTableRows(group, name, page);

    return {
        pageCount: rows ? Math.max(1, Math.ceil(rows.total / rowsPageSize)) : 1,
        note: tableGroups[group].note ?? summary?.file,
        summary,
        summaryError,
        rows,
        rowsError,
        rowsLoading,
    };
};

export default useTableView;
