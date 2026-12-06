import { useState } from "react";
import type { Game } from "../data/season";
import { formatMonth } from "./season/dates";
import type { Season } from "./useSeason";

type Month = { year: number; month: number };

export type CalendarCell = {
    key: string;
    // 0 is an empty cell before the first day of the month.
    day: number;
    game: Game | undefined;
    state: "win" | "loss" | "next" | "none";
    selected: boolean;
};

const monthOf = (game: Game): Month => ({ year: Number(game.date.slice(0, 4)), month: Number(game.date.slice(5, 7)) - 1 });
const monthIndex = (month: Month) => month.year * 12 + month.month;

// The month grid, the month buttons and the selected game of the calendar.
const useCalendar = (season: Season) => {
    const { games, results, nextGame } = season;
    // With no next game the season is over, so open on the last game.
    const start = nextGame ?? games[games.length - 1];
    const [month, setMonth] = useState<Month>(monthOf(start));
    const [selectedId, setSelectedId] = useState(start.id);

    const goTo = (index: number) => setMonth({ year: Math.floor(index / 12), month: index % 12 });
    const index = monthIndex(month);

    // Weeks start on Monday.
    const offset = (new Date(Date.UTC(month.year, month.month, 1)).getUTCDay() + 6) % 7;
    const length = new Date(Date.UTC(month.year, month.month + 1, 0)).getUTCDate();
    const prefix = `${month.year}-${String(month.month + 1).padStart(2, "0")}`;
    const empty: CalendarCell[] = Array.from({ length: offset }, (_, i) => ({ key: `empty-${i}`, day: 0, game: undefined, state: "none", selected: false }));
    const days: CalendarCell[] = Array.from({ length }, (_, i) => {
        const day = i + 1;
        const date = `${prefix}-${String(day).padStart(2, "0")}`;
        const game = games.find((item) => item.date === date);
        const result = game ? results[game.id] : undefined;
        const state = result ? (result.us > result.them ? "win" : "loss") : game !== undefined && game === nextGame ? "next" : "none";
        return { key: date, day, game, state, selected: game !== undefined && game.id === selectedId };
    });

    return {
        title: formatMonth(month.year, month.month),
        cells: [...empty, ...days],
        selected: games.find((game) => game.id === selectedId) ?? games[0],
        select: setSelectedId,
        canGoBack: index > monthIndex(monthOf(games[0])),
        canGoForward: index < monthIndex(monthOf(games[games.length - 1])),
        goBack: () => goTo(index - 1),
        goForward: () => goTo(index + 1),
    };
};

export default useCalendar;
