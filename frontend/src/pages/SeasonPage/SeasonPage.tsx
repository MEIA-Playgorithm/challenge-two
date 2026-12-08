import { useEffect, useRef, useState } from "react";
import { Alert, Center, Loader, Stack, Text } from "@mantine/core";
import type { SeasonGame } from "../../api/season";
import PageLayout from "../../components/layout/PageLayout/PageLayout";
import useExtraCrumb from "../../hooks/useExtraCrumb";
import useGameParam from "../../hooks/useGameParam";
import useMyTeam from "../../hooks/useMyTeam";
import useNextGameState from "../../hooks/useNextGameState";
import useSeason, { type Season } from "../../hooks/useSeason";
import useSeasonGames from "../../hooks/useSeasonGames";
import useSeasonPredictionErrors, { type PredictionErrorsState } from "../../hooks/useSeasonPredictionErrors";
import useSeasonRoster, { type RosterState } from "../../hooks/useSeasonRoster";
import CalendarView, { type CalendarTab } from "./CalendarView";
import NextGameView from "./NextGameView";
import ReviewView from "./ReviewView";

// The page of one replay point. It remounts when the next game changes (key), so the choices for the
// next game and the calendar start fresh.
type ReplayPointProps = {
    season: Season;
    roster: RosterState;
    predictionErrors: PredictionErrorsState;
    tab: CalendarTab;
    onTab: (tab: CalendarTab) => void;
};

const ReplayPoint = ({ season, roster, predictionErrors, tab, onTab }: ReplayPointProps) => {
    const nextGameState = useNextGameState();
    const { gameId, reviewId, openGame, openReview, closeGame } = useGameParam();
    const next = season.nextGame;
    // Only the next game has a game page. Any other id shows the calendar.
    const game = next && next.id === gameId ? next : undefined;
    // Only a game with a result can be reviewed. Any other id shows the calendar.
    const reviewed = season.games.find((item) => item.id === reviewId && season.results[item.id]);
    useExtraCrumb(
        game ? `${game.home ? "vs" : "@"} ${game.opponent.name}` : reviewed && `Review: ${reviewed.home ? "vs" : "@"} ${reviewed.opponent.name}`,
    );

    return (
        <PageLayout>
            {game ? (
                <NextGameView season={season} next={game} state={nextGameState} onBack={closeGame} />
            ) : reviewed ? (
                <ReviewView key={reviewed.id} season={season} game={reviewed} result={season.results[reviewed.id]} onBack={closeGame} />
            ) : (
                <CalendarView season={season} roster={roster} predictionErrors={predictionErrors} tab={tab} onTab={onTab} onPlan={() => next && openGame(next.id)} onReview={openReview} />
            )}
        </PageLayout>
    );
};

// The season of the chosen team. It remounts when the team changes, so it starts on the calendar.
const TeamSeason = ({ teamId, games }: { teamId: string; games: SeasonGame[] }) => {
    const season = useSeason(teamId, games);
    // The roster and the tab live here, above the key, so they stay when the replay moves.
    const roster = useSeasonRoster(teamId, season.replayDate);
    const [tab, setTab] = useState<CalendarTab>("calendar");
    // The errors load only after the Errors tab opens for the first time.
    const predictionErrors = useSeasonPredictionErrors(teamId, tab === "errors");
    return <ReplayPoint key={season.nextGame?.id ?? "season-over"} season={season} roster={roster} predictionErrors={predictionErrors} tab={tab} onTab={setTab} />;
};

// Loads the real games of the team, then shows the season.
const LoadedSeason = ({ teamId }: { teamId: string }) => {
    const { games, loading, error } = useSeasonGames(teamId);
    if (loading) {
        return (
            <Center h="100%">
                <Stack align="center" gap="sm">
                    <Loader />
                    <Text c="dimmed">Loading the season…</Text>
                </Stack>
            </Center>
        );
    }
    if (error !== undefined || games === undefined) {
        return (
            <Alert color="red" title="Could not load the season">
                {error}
            </Alert>
        );
    }
    return <TeamSeason teamId={teamId} games={games} />;
};

// The real 2025-26 season of the team: a calendar of games and a 3 step plan for the next game.
const SeasonPage = () => {
    const { teamId } = useMyTeam();
    const { closeGame } = useGameParam();
    const shownTeam = useRef(teamId);
    // A game or review in the URL belongs to the old team. Close it when the team changes.
    useEffect(() => {
        if (shownTeam.current !== teamId) {
            shownTeam.current = teamId;
            closeGame();
        }
    }, [teamId, closeGame]);
    return <LoadedSeason key={teamId} teamId={teamId} />;
};

export default SeasonPage;
