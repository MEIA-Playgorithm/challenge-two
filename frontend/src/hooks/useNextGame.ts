import { useMemo } from "react";
import type { Game } from "../data/season";
import { matchup } from "./season/matchup";
import { readPlayers } from "./season/predict";
import { rowsFromLineups } from "./season/rotation";
import useGamePlayers from "./useGamePlayers";
import usePlan from "./usePlan";
import usePlanningCriteria from "./usePlanningCriteria";
import useRest from "./useRest";
import useSubstitutions from "./useSubstitutions";
import useWinChance from "./useWinChance";
import type { NextGameState } from "./useNextGameState";
import type { Season } from "./useSeason";

// The 2 steps for the next game. Predict only predicts. Decide uses the predictions.
const useNextGame = (season: Season, next: Game, state: NextGameState) => {
    const { team } = season;
    const winChance = useWinChance(team.id, next.gameId);

    // The real players of both teams with their predictions. The steps wait for both.
    const ours = useGamePlayers(team.id, next.gameId);
    const theirs = useGamePlayers(next.opponent.id, next.gameId);
    const playersState = { loading: ours.loading || theirs.loading, error: ours.error ?? theirs.error };
    const ready = !playersState.loading && !playersState.error;

    // Step 1: predict.
    const prediction = useMemo(() => readPlayers(ours.players), [ours.players]);

    // The likely five of each team and the edge at each position. A prediction, not a decision.
    const matchupRows = useMemo(() => matchup(prediction.players, readPlayers(theirs.players).players), [prediction, theirs.players]);

    // Step 2: decide. The profile of the coach (an AHP preset) gives the weights of the TOPSIS ranking.
    const criteriaState = usePlanningCriteria();
    const presets = criteriaState.criteria?.presets ?? [];
    const preset = presets.find((item) => item.name === state.preset) ?? presets[0];
    const comparisons = preset?.comparisons;

    // The backend plans the starting five and the minutes exactly (0/1 linear program) and with a genetic algorithm.
    const planState = usePlan(team.id, next.gameId, ready, comparisons, state.locks);
    const planResponse = planState.response;
    const planRows = useMemo(() => {
        if (!planResponse) return [];
        const minutesOf = new Map(planResponse.plan?.minutes.map((item) => [item.player_id, item.minutes]));
        const slotOf = new Map(planResponse.plan?.starters.map((item) => [item.player_id, item.slot]));
        return planResponse.players.map((item) => ({ ...item, minutes: minutesOf.get(item.player_id) ?? 0, slot: slotOf.get(item.player_id) }));
    }, [planResponse]);
    const slotOrder = ["G", "F", "C"];
    const startingFive = planRows.filter((row) => row.slot).sort((a, b) => slotOrder.indexOf(a.slot ?? "") - slotOrder.indexOf(b.slot ?? ""));

    // The substitutions (Markov decision process) have the same inputs as the plan. They never block the plan.
    const substitutionsState = useSubstitutions(team.id, next.gameId, ready, comparisons, state.locks);
    const substitutionsResponse = substitutionsState.response;
    const substitutions = useMemo(() => {
        if (!substitutionsResponse || substitutionsResponse.lock_error || substitutionsResponse.error) return undefined;
        const balanced = substitutionsResponse.paths.find((path) => path.context === "balanced");
        if (!balanced) return undefined;
        const names = new Map(planResponse?.players.map((item) => [item.player_id, item.name]));
        return { ...substitutionsResponse, rows: rowsFromLineups(balanced.lineups, names) };
    }, [substitutionsResponse, planResponse]);
    const substitutionsMessage = substitutionsResponse?.lock_error ?? substitutionsResponse?.error ?? undefined;

    // Who plays and who rests in the next games (0/1 linear program), with the same inputs as the plan.
    const restState = useRest(team.id, next.gameId, ready, comparisons, state.locks);

    return { ...state, playersState, opponentName: next.opponent.name, winChance, prediction, matchupRows, criteriaState, presets, preset, planState, planRows, startingFive, substitutions, substitutionsMessage, substitutionsState, restState };
};

export type NextGamePlan = ReturnType<typeof useNextGame>;

export default useNextGame;
