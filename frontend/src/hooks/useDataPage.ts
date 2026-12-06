import { useState } from "react";
import type { TableGroup } from "../api/data";
import { tableGroups } from "./useTableView";

export const dataTabs = [
    { value: "catalogue", label: "Catalogue" },
    { value: "raw", label: "Raw" },
    { value: "processed", label: "Processed" },
    { value: "features", label: "Features" },
];

type Selection = { name: string; page: number };

// The state shared by the tabs of the Data page: the open tab, and the table and page of each table tab.
const useDataPage = () => {
    const [tab, setTab] = useState("catalogue");
    const [selection, setSelection] = useState<Record<TableGroup, Selection>>({
        raw: { name: "games", page: 1 },
        processed: { name: "games", page: 1 },
        features: { name: "game_features", page: 1 },
    });

    const chooseTab = (value: string | null) => {
        const option = dataTabs.find((item) => item.value === value);
        if (option) setTab(option.value);
    };

    // Returns false when the value is not a table of the group.
    const chooseTable = (group: TableGroup, value: string) => {
        const option = tableGroups[group].options.find((item) => item.value === value);
        if (!option) return false;
        setSelection((current) => ({ ...current, [group]: { name: option.value, page: 1 } }));
        return true;
    };

    const setPage = (group: TableGroup, page: number) => {
        setSelection((current) => ({ ...current, [group]: { ...current[group], page } }));
    };

    // Opens the Raw tab with this table.
    const openTable = (value: string) => {
        if (chooseTable("raw", value)) setTab("raw");
    };

    return { tab, chooseTab, selection, chooseTable, setPage, openTable };
};

export default useDataPage;
