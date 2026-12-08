import { ActionIcon, Group, SegmentedControl, Text, UnstyledButton } from "@mantine/core";
import PageGrid from "../../components/layout/PageGrid/PageGrid";
import PanelCard from "../../components/PanelCard/PanelCard";
import useCalendar from "../../hooks/useCalendar";
import type { Season } from "../../hooks/useSeason";
import type { PredictionErrorsState } from "../../hooks/useSeasonPredictionErrors";
import type { RosterState } from "../../hooks/useSeasonRoster";
import classes from "./CalendarView.module.css";
import ErrorsView from "./ErrorsView";
import NextGameCard from "./NextGameCard";
import ResultCard from "./ResultCard";
import RosterTable from "./RosterTable";
import WinsView from "./WinsView";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

const stateClasses = { win: classes.win, loss: classes.loss, next: classes.next, none: "" };

export type CalendarTab = "calendar" | "roster" | "errors" | "wins";

type CalendarViewProps = {
    season: Season;
    roster: RosterState;
    predictionErrors: PredictionErrorsState;
    tab: CalendarTab;
    onTab: (tab: CalendarTab) => void;
    onPlan: () => void;
    onReview: (gameId: number) => void;
};

// The season as a month grid, or the real roster. Click a game to see its result card.
const CalendarView = ({ season, roster, predictionErrors, tab, onTab, onPlan, onReview }: CalendarViewProps) => {
    const calendar = useCalendar(season);
    const { selected } = calendar;

    return (
        <PageGrid>
            <PanelCard
                title={tab === "calendar" ? calendar.title : tab === "roster" ? "Roster" : tab === "wins" ? "Expected wins" : "Prediction errors"}
                description={tab === "calendar" ? "Click a game to see its result. Click Review to compare the predictions with the box score." : undefined}
                span={2}
                footer={
                    <>
                        {tab === "calendar" && (
                            <Group justify="space-between">
                                <ActionIcon variant="default" aria-label="Previous month" disabled={!calendar.canGoBack} onClick={calendar.goBack}>‹</ActionIcon>
                                <Text size="sm" c="dimmed">Mint: win. Red: loss. Mint border: next game.</Text>
                                <ActionIcon variant="default" aria-label="Next month" disabled={!calendar.canGoForward} onClick={calendar.goForward}>›</ActionIcon>
                            </Group>
                        )}
                        <SegmentedControl
                            size="xs"
                            value={tab}
                            onChange={(value) => onTab(value === "roster" ? "roster" : value === "errors" ? "errors" : value === "wins" ? "wins" : "calendar")}
                            data={[
                                { value: "calendar", label: "Calendar" },
                                { value: "roster", label: "Roster" },
                                { value: "errors", label: "Errors" },
                                { value: "wins", label: "Wins" },
                            ]}
                        />
                    </>
                }
            >
                {tab === "roster" ? (
                    <RosterTable state={roster} teamName={season.team.name} />
                ) : tab === "wins" ? (
                    <WinsView teamId={season.team.id} gameId={season.nextGame?.gameId} />
                ) : tab === "errors" ? (
                    <ErrorsView state={predictionErrors} played={season.games.length - season.gamesLeft} />
                ) : (
                <div className={classes.grid}>
                    {WEEKDAYS.map((day) => (
                        <Text key={day} size="xs" c="dimmed" className={classes.weekday}>{day}</Text>
                    ))}
                    {calendar.cells.map((cell) => {
                        if (cell.day === 0) return <div key={cell.key} className={`${classes.cell} ${classes.empty}`} />;
                        if (!cell.game) {
                            return (
                                <div key={cell.key} className={classes.cell}>
                                    <Text size="xs" c="dimmed">{cell.day}</Text>
                                </div>
                            );
                        }
                        const game = cell.game;
                        const result = season.results[game.id];
                        const isNext = cell.state === "next";
                        return (
                            <UnstyledButton
                                key={cell.key}
                                className={`${classes.cell} ${stateClasses[cell.state]} ${cell.selected ? classes.selected : ""}`}
                                onClick={isNext ? onPlan : () => calendar.select(game.id)}
                            >
                                <Text size="xs" c="dimmed">{cell.day}</Text>
                                <Text size="xs" fw={600}>{game.home ? "vs" : "@"} {game.opponent.code}</Text>
                                <Text size="xs" c={isNext ? "mint" : "dimmed"}>{isNext ? "Plan game ›" : result ?`${result.us}-${result.them}` : " "}</Text>
                            </UnstyledButton>
                        );
                    })}
                </div>
                )}
            </PanelCard>
            <div className={classes.side}>
                <NextGameCard season={season} onPlan={onPlan} />
                <ResultCard key={`${selected.id}-${JSON.stringify(season.results[selected.id])}`} game={selected} season={season} onPlan={onPlan} onReview={() => onReview(selected.id)} onReplay={() => season.replayFrom(selected.id)} />
            </div>
        </PageGrid>
    );
};

export default CalendarView;
