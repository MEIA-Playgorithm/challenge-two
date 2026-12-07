export type Page = { key: string; path: string; label: string; description: string };

// Single source for the router, the breadcrumbs and the landing cards.
export const pages = [
    { key: "home", path: "/", label: "Home", description: "Overview of Playgorithm." },
    { key: "season", path: "/season", label: "Season", description: "The real 2025-26 season of your team: replay it game by game, plan the next game and review the results." },
    { key: "models", path: "/models", label: "Models", description: "Compare the taught techniques for each prediction and see the chosen one." },
    { key: "data", path: "/data", label: "Data", description: "Browse the datasets: raw files, processed tables and model features." },
] as const satisfies readonly Page[];

export type PagePath = (typeof pages)[number]["path"];

export const getPage = <P extends PagePath>(path: P) =>
    pages.find((page) => page.path === path) as Extract<(typeof pages)[number], { path: P }>;
