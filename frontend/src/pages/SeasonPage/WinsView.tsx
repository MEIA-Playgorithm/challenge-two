import { Center, Group, Loader, Stack, Table, Text } from "@mantine/core";
import useExpectedWins from "../../hooks/useExpectedWins";
import { teamName } from "../../config/teams";
import classes from "./WinsView.module.css";

const WIDTH = 10;
const HEIGHT = 100;

type WinsViewProps = { teamId: string; gameId: string | undefined };

// The spread of the final wins over the rest of the season, from the next game on.
const WinsView = ({ teamId, gameId }: WinsViewProps) => {
    const state = useExpectedWins(teamId, gameId);
    const { wins, error, loading } = state;

    if (gameId === undefined) {
        return <Text c="dimmed">The season is over. No games are left to simulate.</Text>;
    }
    if (error !== undefined) {
        return <Text c="red">Could not simulate the season: {error}</Text>;
    }
    if (loading || wins === undefined || state.bars === undefined) {
        return (
            <Center py="xl">
                <Stack align="center" gap="sm">
                    <Loader />
                    <Text c="dimmed">Simulating the rest of the season… (the first time takes about 2 minutes)</Text>
                </Stack>
            </Center>
        );
    }

    const { bars, top } = state;
    return (
        <Stack gap="md">
            <Stack gap={0}>
                <Text fw={600} size="lg">
                    Expected wins: {wins.mean.toFixed(1)} (90% range {wins.interval.low} to {wins.interval.high})
                </Text>
                <Text c="dimmed">
                    Record so far {state.recordSoFar}, {wins.games_left} games left. Expected final record: ≈ {state.expectedRecord}
                </Text>
            </Stack>
            <Stack gap={2}>
                <svg className={classes.chart} viewBox={`0 0 ${bars.length * WIDTH} ${HEIGHT}`} preserveAspectRatio="none" role="img" aria-label="Distribution of the final wins">
                    {bars.map((item, i) => {
                        const inRange = item.wins >= wins.interval.low && item.wins <= wins.interval.high;
                        const height = (item.simulated / top) * HEIGHT;
                        const mark = HEIGHT - (item.exact / top) * HEIGHT;
                        return (
                            <g key={item.wins}>
                                <title>{`${item.wins} wins: simulated ${(item.simulated * 100).toFixed(1)}%, exact ${(item.exact * 100).toFixed(1)}%`}</title>
                                <rect className={`${classes.bar} ${inRange ? classes.inRange : ""}`} x={i * WIDTH + 1} width={WIDTH - 2} y={HEIGHT - height} height={height} />
                                <line className={classes.exact} x1={i * WIDTH + 1} x2={(i + 1) * WIDTH - 1} y1={mark} y2={mark} />
                            </g>
                        );
                    })}
                </svg>
                <Group justify="space-between">
                    <Text size="xs" c="dimmed">{bars[0].wins} wins</Text>
                    <Text size="xs" c="dimmed">Bars: simulated share. White line: exact probability. Bright bars: 90% range.</Text>
                    <Text size="xs" c="dimmed">{bars[bars.length - 1].wins} wins</Text>
                </Group>
            </Stack>
            <Text size="sm" c="dimmed">
                {wins.simulations.toLocaleString("en-US")} simulated seasons (seed {wins.seed}). The exact Poisson-binomial distribution checks the simulation: the largest gap is {state.gapPoints.toFixed(1)} points.
            </Text>
            <Table>
                <Table.Thead>
                    <Table.Tr>
                        <Table.Th>Next games</Table.Th>
                        <Table.Th ta="right">Win chance</Table.Th>
                    </Table.Tr>
                </Table.Thead>
                <Table.Tbody>
                    {state.next.map((game) => (
                        <Table.Tr key={game.game_id}>
                            <Table.Td>{game.date} {game.home ? "vs" : "@"} {teamName(game.opponent_id)}</Table.Td>
                            <Table.Td ta="right">{(game.win_chance * 100).toFixed(1)}%</Table.Td>
                        </Table.Tr>
                    ))}
                </Table.Tbody>
            </Table>
        </Stack>
    );
};

export default WinsView;
