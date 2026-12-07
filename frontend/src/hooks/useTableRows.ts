import { useEffect, useState } from "react";
import { getTableRows, type RowsPage, type TableGroup } from "../api/data";

export const rowsPageSize = 50;

// Loads one page of rows of a table. Pages start at 1.
// The previous page stays in rows while the next one loads. A new table clears the rows.
const useTableRows = (group: TableGroup, name: string, page: number) => {
    const [loaded, setLoaded] = useState<RowsPage>();
    const [error, setError] = useState<string>();

    useEffect(() => {
        const controller = new AbortController();
        setError(undefined);
        getTableRows(group, name, rowsPageSize, (page - 1) * rowsPageSize, controller.signal)
            .then(setLoaded)
            .catch((err: Error) => {
                if (!controller.signal.aborted) setError(err.message);
            });
        return () => controller.abort();
    }, [group, name, page]);

    const rows = loaded?.name === name ? loaded : undefined;
    const loading = !error && rows?.offset !== (page - 1) * rowsPageSize;

    return { rows, error, loading };
};

export default useTableRows;
