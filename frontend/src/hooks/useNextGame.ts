import { useMemo, useRef } from "react";
import type { Game } from "../data/season";
import { matchup } from "./season/matchup";
import { readPlayers } from "./season/predict";
import { buildRotation, rowsFromLineups } from "./season/rotation";
import { isTired } from "./season/status";
import useGamePlayers from "./useGamePlayers";
import usePlanningCriteria from "./usePlanningCriteria";
import usePlanningCorrelations from "./usePlanningCorrelations";
import useMinutes from "./useMinutes";
import useEvaluation from "./useEvaluation";
import useRest from "./useRest";
import useRanking from "./useRanking";
import useSubstitutions from "./useSubstitutions";
import useWinChance from "./useWinChance";
import type { NextGameState } from "./useNextGameState";
import type { Season } from "./useSeason";

// The 3 steps for the next game. Predict only predicts. Decide uses the predictions.
// Evaluate asks the backend to score 3 plans on the plan value and on the predicted margin.
const sameMatrix = (a: number[][], b: number[][] | undefined) =>
    b !== undefined && a.every((row, i) => row.every((value, j) => Math.abs(value - b[i][j]) <= 1e-3 * Math.max(Math.abs(value), Math.abs(b[i][j]))));

const useNextGame = (season: Season, next: Game, state: NextGameState) => {
    const { team } = season;
    // The win chance of the team is real. Step 3 waits for it.
    const winChance = useWinChance(team.id, next.gameId);
    const realChance = winChance.winChance?.win_probability;

    // The real players of both teams with their predictions. The steps wait for both.
    const ours = useGamePlayers(team.id, next.gameId);
    const theirs = useGamePlayers(next.opponent.id, next.gameId);
    const playersState = { loading: ours.loading || theirs.loading, error: ours.error ?? theirs.error };

    // Step 1: predict.
    const prediction = useMemo(() => readPlayers(ours.players), [ours.players]);

    // The likely five of each team and the edge at each position. A prediction, not a decision.
    const matchupRows = useMemo(() => matchup(prediction.players, readPlayers(theirs.players).players), [prediction, theirs.players]);

    // Step 2: decide. The backend ranks the players (AHP weights and TOPSIS). The backend plans the minutes with linear programming.
    const { criteria, error: criteriaError } = usePlanningCriteria();
    const correlations = usePlanningCorrelations(state.step >= 1);
    const comparisons = state.comparisons ?? criteria?.presets[0]?.comparisons;
    const preset = criteria?.presets.find((item) => sameMatrix(item.comparisons, comparisons))?.name ?? "Custom";
    const presetOptions = (criteria?.presets.map((item) => item.name) ?? []).concat(preset === "Custom" && comparisons ? ["Custom"] : []);
    const setPreset = (name: string) => {
        const found = criteria?.presets.find((item) => item.name === name);
        if (found) state.setComparisons(found.comparisons);
    };
    // The coach says how much more important criterion i is than criterion j (1/9 to 9). The matrix stays reciprocal.
    const setPair = (i: number, j: number, value: number) => {
        if (!comparisons) return;
        state.setComparisons(comparisons.map((row, r) => row.map((old, c) => (r === i && c === j ? value : r === j && c === i ? 1 / value : old))));
    };
    const rankingState = useRanking(team.id, next.gameId, !playersState.loading && !playersState.error, comparisons, state.locks);
    const response = rankingState.ranking;
    const lockError = response?.lock_error ?? undefined;
    const ranking = useMemo(() => {
        const byId = new Map(prediction.players.map((item) => [item.player.playerId, item]));
        return (response?.players ?? []).flatMap((item) => {
            const found = byId.get(item.player_id);
            if (!found) return [];
            return [{ prediction: found, status: prediction.statuses[found.player.id], closeness: item.closeness, starter: item.starter, slot: item.slot, offPosition: item.off_position, availability: item.availability, canStart: item.can_start, values: item.values }];
        });
    }, [response, prediction]);
    const minutesState = useMinutes(team.id, next.gameId, !playersState.loading && !playersState.error, comparisons, state.locks);
    const minutesResponse = minutesState.response;
    const minutesLockError = minutesResponse?.lock_error ?? undefined;
    const decision = useMemo(() => {
        if (!minutesResponse || minutesLockError) return undefined;
        const used = minutesResponse.plan;
        if (!used) return undefined;
        const minutesOf = new Map(used.minutes.map((item) => [item.player_id, item.minutes]));
        const rows = ranking
            .map((item) => ({
                id: item.prediction.player.id,
                name: item.prediction.player.name,
                minutes: minutesOf.get(item.prediction.player.playerId) ?? 0,
                tired: isTired(item.status),
                starter: item.starter,
            }))
            .sort((a, b) => b.minutes - a.minutes);
        const playing = rows.filter((row) => row.minutes > 0);
        // The timeline needs a plan that meets every limit.
        const blocks = used.limits_met ? buildRotation(playing) : undefined;
        const timeline = blocks && playing.map((row, i) => ({ ...row, blocks: blocks[i] }));
        return { rows, rotation: playing.length, used, limits: minutesResponse.limits, limitsMet: used.limits_met, timeline };
    }, [minutesResponse, minutesLockError, ranking]);
    // The substitutions (Markov decision process) have the same inputs as the minutes. They never block the minutes.
    const substitutionsState = useSubstitutions(team.id, next.gameId, !playersState.loading && !playersState.error, comparisons, state.locks);
    const substitutionsResponse = substitutionsState.response;
    const substitutions = useMemo(() => {
        if (!substitutionsResponse || substitutionsResponse.lock_error || substitutionsResponse.error) return undefined;
        const names = new Map(ranking.map((item) => [item.prediction.player.playerId, item.prediction.player.name]));
        return {
            ...substitutionsResponse,
            fixedRows: rowsFromLineups(substitutionsResponse.fixed, names),
            pathRows: substitutionsResponse.paths.map((path) => ({ context: path.context, rows: rowsFromLineups(path.lineups, names) })),
        };
    }, [substitutionsResponse, ranking]);
    const restState = useRest(team.id, next.gameId, !playersState.loading && !playersState.error, comparisons, state.locks);
    const substitutionsMessage = substitutionsResponse?.lock_error ?? substitutionsResponse?.error ?? undefined;
    const starterNames = ranking.filter((item) => item.starter).map((item) => item.prediction.player.name);
    const slotOrder = ["G", "F", "C"];
    const startingFive = ranking
        .filter((item) => item.starter && item.slot)
        .sort((a, b) => slotOrder.indexOf(a.slot ?? "") - slotOrder.indexOf(b.slot ?? ""))
        .map((item) => ({ id: item.prediction.player.id, slot: item.slot ?? "", name: item.prediction.player.name, position: item.prediction.player.position, offPosition: item.offPosition }));
    const starting = response?.starting ?? undefined;
    // Keep the last known threshold for the Doubtful tooltip when the starting block is null. The fallback is 50%.
    const threshold = useRef(0.5);
    if (starting) threshold.current = starting.availability_threshold;
    const availabilityThreshold = threshold.current;

    // Step 3: evaluate.
    // Evaluate waits until the ranking and the minutes answer the current inputs.
    const planCurrent = rankingState.fresh && minutesState.fresh;
    const evaluationState = useEvaluation(team.id, next.gameId, !playersState.loading && !playersState.error, comparisons, state.locks);

    return { ...state, comparisons, preset, presetOptions, setPreset, setPair, criteria, criteriaError, correlations, weights: response?.weights, consistencyRatio: response?.consistency_ratio, consistent: response?.consistent, rankingState, playersState, opponentName: next.opponent.name, winChance, prediction, matchupRows, ranking, starterNames, startingFive, starting, availabilityThreshold, lockError, planCurrent, evaluationState, minutesState, minutesLockError, decision, substitutions, substitutionsMessage, substitutionsState, restState };
};

export type NextGamePlan = ReturnType<typeof useNextGame>;

export default useNextGame;
