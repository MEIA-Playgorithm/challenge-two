import { Center, Loader, SimpleGrid, Stack, Table, Text } from "@mantine/core";
import Stat from "../../components/Stat/Stat";
import usePredictionErrors from "../../hooks/usePredictionErrors";
import type { PredictionErrorsState } from "../../hooks/useSeasonPredictionErrors";
import classes from "./ErrorsView.module.css";

const percent = (value: number) => `${(value * 100).toFixed(1)}%`;

// A small line of values. The low end of the scale is 0 and the high end is "top".
const Line = ({ label, values, top, last }: { label: string; values: number[]; top: number; last: string }) => {
    const points = values.map((value, i) => `${values.length === 1 ? 50 : (i / (values.length - 1)) * 100},${40 - (value / top) * 40}`).join(" ");
    return (
        <Stack gap={2}>
            <Text size="sm" c="dimmed">{label}: {last}</Text>
            <svg className={classes.chart} viewBox="0 0 100 40" preserveAspectRatio="none" role="img" aria-label={label}>
                <polyline className={classes.line} points={points} />
            </svg>
        </Stack>
    );
};

type ErrorsViewProps = { state: PredictionErrorsState; played: number };

// The errors of the predictions over the games played before the replay point.
const ErrorsView = ({ state, played }: ErrorsViewProps) => {
    const { errors, error } = state;
    const totals = usePredictionErrors(errors?.games ?? [], played);

    if (error !== undefined) {
        return <Text c="red">Could not load the prediction errors: {error}</Text>;
    }
    if (errors === undefined) {
        return (
            <Center py="xl">
                <Stack align="center" gap="sm">
                    <Loader />
                    <Text c="dimmed">Scoring the season… (the first time takes about 3 minutes)</Text>
                </Stack>
            </Center>
        );
    }
    if (totals === undefined) {
        return <Text c="dimmed">No played games yet. Move the replay point forward.</Text>;
    }

    const lastAccuracy = totals.running[totals.running.length - 1].accuracy;
    const topMae = Math.max(...totals.running.map((point) => point.pointsMae));
    return (
        <Stack gap="md">
            <SimpleGrid cols={{ base: 2, sm: 4 }}>
                <Stat label="Win accuracy" value={percent(totals.accuracy)} hint={`${totals.correct} of ${totals.count}`} />
                <Stat label="Log loss" value={totals.logLoss.toFixed(3)} hint={errors.game_result_technique} />
                <Stat label="Brier" value={totals.brier.toFixed(3)} hint={errors.game_result_technique} />
                <Stat
                    label="Availability accuracy"
                    value={percent(totals.availabilityAccuracy)}
                    hint={`Always plays: ${percent(totals.alwaysPlays)}`}
                />
            </SimpleGrid>
            <SimpleGrid cols={{ base: 1, sm: 3 }}>
                <Stat label="MAE points" value={totals.pointsMae.toFixed(2)} hint={errors.player_technique} />
                <Stat label="MAE rebounds" value={totals.reboundsMae.toFixed(2)} hint={errors.player_technique} />
                <Stat label="MAE assists" value={totals.assistsMae.toFixed(2)} hint={errors.player_technique} />
            </SimpleGrid>
            <SimpleGrid cols={{ base: 1, sm: 2 }}>
                <Line label="Running win accuracy" values={totals.running.map((point) => point.accuracy)} top={1} last={percent(lastAccuracy)} />
                <Line
                    label="Running points MAE"
                    values={totals.running.map((point) => point.pointsMae)}
                    top={topMae}
                    last={`${totals.pointsMae.toFixed(2)} (scale 0 to ${topMae.toFixed(1)})`}
                />
            </SimpleGrid>
            <Table>
                <Table.Thead>
                    <Table.Tr>
                        <Table.Th>Last played games</Table.Th>
                        <Table.Th ta="right">Win chance</Table.Th>
                        <Table.Th ta="right">Result</Table.Th>
                        <Table.Th ta="right">Points MAE</Table.Th>
                    </Table.Tr>
                </Table.Thead>
                <Table.Tbody>
                    {totals.last.map((game) => (
                        <Table.Tr key={game.game_id}>
                            <Table.Td>{game.date} {game.home ? "home" : "away"}</Table.Td>
                            <Table.Td ta="right">{percent(game.win_chance)}</Table.Td>
                            <Table.Td ta="right" c={game.correct ? "mint" : "red"}>
                                {game.won ? "Won" : "Lost"}, {game.correct ? "right" : "wrong"}
                            </Table.Td>
                            <Table.Td ta="right">{game.pointsMae.toFixed(2)}</Table.Td>
                        </Table.Tr>
                    ))}
                </Table.Tbody>
            </Table>
        </Stack>
    );
};

export default ErrorsView;
