import { useEffect, useState } from "react";
import { getTableSummary, type TableGroup, type TableSummary } from "../api/data";

// Loads the row count and the missing values of one table.
const useTableSummary = (group: TableGroup, name: string) => {
    const [summary, setSummary] = useState<TableSummary>();
    const [error, setError] = useState<string>();

    useEffect(() => {
        const controller = new AbortController();
        setSummary(undefined);
        setError(undefined);
        getTableSummary(group, name, controller.signal)
            .then(setSummary)
            .catch((err: Error) => {
                if (!controller.signal.aborted) setError(err.message);
            });
        return () => controller.abort();
    }, [group, name]);

    return { summary, error };
};

export default useTableSummary;
