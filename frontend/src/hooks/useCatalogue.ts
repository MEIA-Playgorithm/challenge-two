import { useEffect, useState } from "react";
import { getCatalogue, type CatalogueSource } from "../api/data";

const units = ["B", "KB", "MB", "GB"];

// Formats a size in bytes, for example 1536 becomes "1.5 KB".
export const formatSize = (bytes: number) => {
    let value = bytes;
    let unit = 0;
    while (value >= 1024 && unit < units.length - 1) {
        value /= 1024;
        unit += 1;
    }
    return `${unit === 0 ? value : value.toFixed(1)} ${units[unit]}`;
};

// The file name without its folders, for example "csv/Games.csv" becomes "Games.csv".
export const fileName = (path: string) => path.split(/[\\/]/).pop() ?? path;

// True when training uses at least one file of the source.
export const isUsedInTraining = (source: CatalogueSource) => source.files.some((file) => file.table !== null);

// Loads every dataset on disk, with the totals shown above the list.
const useCatalogue = () => {
    const [sources, setSources] = useState<CatalogueSource[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string>();

    useEffect(() => {
        const controller = new AbortController();
        getCatalogue(controller.signal)
            .then((loaded) => {
                setSources(loaded);
                setLoading(false);
            })
            .catch((err: Error) => {
                if (controller.signal.aborted) return;
                setError(err.message);
                setLoading(false);
            });
        return () => controller.abort();
    }, []);

    const files = sources.flatMap((source) => source.files);
    const sum = (list: { size_bytes: number }[]) => list.reduce((total, item) => total + item.size_bytes, 0);

    return {
        sources,
        loading,
        error,
        sourceCount: sources.length,
        fileCount: files.length,
        totalSize: sum(files),
        trainingSize: sum(files.filter((file) => file.table !== null)),
    };
};

export default useCatalogue;
