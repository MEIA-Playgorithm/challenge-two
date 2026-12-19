import { Alert, Badge, Divider, Group, Loader, SegmentedControl, Select, Stack, Table, Text, Tooltip } from "@mantine/core";
import PageGrid from "../../components/layout/PageGrid/PageGrid";
import PanelCard from "../../components/PanelCard/PanelCard";
import type { Lock } from "../../api/planning";
import type { NextGamePlan } from "../../hooks/useNextGame";
import Convergence from "./Convergence";
import PlanMethods from "./PlanMethods";
import PlayersGate from "./PlayersGate";
import RestPlan from "./RestPlan";
import RotationTimeline from "./RotationTimeline";

const lockOptions = [
    { value: "auto", label: "Free" },
    { value: "starter", label: "Starter" },
    { value: "out", label: "Out" },
];

// Step 2. The decision layer only decides. It uses the predictions of step 1.
const DecideView = ({ plan }: { plan: NextGamePlan }) => {
    const { planState, planRows, startingFive, substitutions, substitutionsMessage, substitutionsState, criteriaState, presets, preset } = plan;
    const result = planState.response;
    const game = result?.plan;
    const genetic = result?.genetic_algorithm ?? null;
    const limits = result?.limits;
    const criteria = criteriaState.criteria?.criteria ?? [];
    const planMessage = result?.lock_error ?? result?.error;
    return (
        <PlayersGate state={plan.playersState}>
        <PageGrid>
            <PanelCard title="Players" description="Production and chance to play come from the predictions. The profile weighs the criteria (AHP) and ranks the players (TOPSIS). Lock: Starter must start, Out cannot play.">
                {criteriaState.error && <Alert color="red" mb="sm" title="The profiles failed">{criteriaState.error}</Alert>}
                {preset && (
                    <Stack gap={4} mb="sm">
                        <SegmentedControl
                            size="xs"
                            data={presets.map((item) => item.name)}
                            value={preset.name}
                            onChange={plan.setPreset}
                            aria-label="Profile of the coach"
                        />
                        <Group gap={6}>
                            {criteria.map((criterion, i) => (
                                <Tooltip key={criterion.key} label={criterion.hint} multiline w={220}>
                                    <Badge size="xs" variant="light">{criterion.label} {Math.round((preset.weights[i] ?? 0) * 100)}%</Badge>
                                </Tooltip>
                            ))}
                            <Text size="xs" c={preset.consistency_ratio < 0.1 ? "dimmed" : "red"}>CR {preset.consistency_ratio.toFixed(3)}</Text>
                        </Group>
                    </Stack>
                )}
                {planState.loading && (
                    <Group gap="xs" mb="sm">
                        <Loader size="xs" />
                        <Text size="xs" c="dimmed">Updating the plan…</Text>
                    </Group>
                )}
                {planState.error && <Alert color="red" mb="sm" title="The plan failed">{planState.error}</Alert>}
                <Table miw={480} horizontalSpacing="xs">
                    <Table.Thead>
                        <Table.Tr>
                            <Table.Th>Player</Table.Th>
                            <Table.Th>Prod</Table.Th>
                            <Table.Th>TOPSIS</Table.Th>
                            <Table.Th>Plays</Table.Th>
                            <Table.Th>Min</Table.Th>
                            <Table.Th>Value/min</Table.Th>
                            <Table.Th>Lock</Table.Th>
                        </Table.Tr>
                    </Table.Thead>
                    <Table.Tbody>
                        {planRows.map((row) => (
                            <Table.Tr key={row.player_id}>
                                <Table.Td>
                                    <Group gap={4} wrap="nowrap">
                                        <Text size="sm" fw={row.slot ? 600 : 400} truncate maw={110} title={`${row.name}, ${row.position}`}>{row.name}</Text>
                                        {row.tired && <Badge size="xs" color="red" variant="light">Tired</Badge>}
                                    </Group>
                                </Table.Td>
                                <Table.Td>{row.production.toFixed(1)}</Table.Td>
                                <Table.Td>{row.closeness.toFixed(2)}</Table.Td>
                                <Table.Td c={row.availability < 0.5 ? "dimmed" : undefined}>
                                    <Group gap="xs" wrap="nowrap">
                                        {Math.round(row.availability * 100)}%
                                        {row.availability < 0.5 && <Badge size="xs" color="yellow" variant="light">Doubtful</Badge>}
                                    </Group>
                                </Table.Td>
                                <Table.Td>{row.predicted_minutes.toFixed(1)}</Table.Td>
                                <Table.Td>{row.value_per_minute.toFixed(2)}</Table.Td>
                                <Table.Td>
                                    <Select
                                        size="xs"
                                        w={84}
                                        aria-label={`Lock ${row.name}`}
                                        data={lockOptions}
                                        value={plan.locks[row.player_id] ?? "auto"}
                                        onChange={(value) => plan.setLock(row.player_id, value === "starter" || value === "out" ? (value as Lock) : undefined)}
                                        allowDeselect={false}
                                    />
                                </Table.Td>
                            </Table.Tr>
                        ))}
                    </Table.Tbody>
                </Table>
            </PanelCard>
            <PanelCard
                title="Game plan"
                description={
                    limits
                        ? `A 0/1 linear program finds the best starting five and minutes. A genetic algorithm solves the same problem for comparison. ${limits.total} minutes in steps of ${limits.step}. Each player plays 0 or ${limits.min_player}-${limits.max_player}. Starters play at least ${limits.min_starter}. ${limits.min_rotation}-${limits.max_rotation} players. Tired players: at most ${limits.max_tired}.`
                        : "A 0/1 linear program finds the best starting five and minutes. A genetic algorithm solves the same problem for comparison."
                }
            >
                {planMessage && <Alert color="red" title="No plan">{planMessage}</Alert>}
                {!result && !planState.error && <Text size="sm" c="dimmed">Planning…</Text>}
                {game && (
                    <Stack gap="md">
                        <PlanMethods exact={game} genetic={genetic} gap={result?.gap ?? null} />
                        <Stack gap={4}>
                            <Text size="sm" fw={500}>Starting five</Text>
                            <Group gap="xs">
                                {startingFive.map((starter) => (
                                    <Group key={starter.player_id} gap={4} wrap="nowrap">
                                        <Text size="xs" c="dimmed">{starter.slot}</Text>
                                        <Text size="sm">{starter.name}</Text>
                                        {starter.position !== starter.slot && <Badge size="xs" color="yellow" variant="light">{starter.position} at {starter.slot}</Badge>}
                                    </Group>
                                ))}
                            </Group>
                        </Stack>
                        <Table miw={240}>
                            <Table.Thead>
                                <Table.Tr>
                                    <Table.Th>Player</Table.Th>
                                    <Table.Th>Min</Table.Th>
                                </Table.Tr>
                            </Table.Thead>
                            <Table.Tbody>
                                {planRows
                                    .filter((row) => row.minutes > 0)
                                    .sort((a, b) => b.minutes - a.minutes)
                                    .map((row) => (
                                        <Table.Tr key={row.player_id}>
                                            <Table.Td>{row.name}</Table.Td>
                                            <Table.Td>{row.minutes}</Table.Td>
                                        </Table.Tr>
                                    ))}
                            </Table.Tbody>
                        </Table>
                        {genetic && <Convergence history={genetic.history} />}
                    </Stack>
                )}
                <Divider my="md" label="Next games" labelPosition="left" />
                <RestPlan state={plan.restState} />
            </PanelCard>
            <PanelCard title="Substitutions" description="A Markov decision process chooses the 5 players of each block.">
                {substitutionsMessage && <Alert color="red" title="No MDP plan">{substitutionsMessage}</Alert>}
                {!substitutions && !substitutionsMessage && (
                    substitutionsState.error ? (
                        <Text size="xs" c="red">The MDP failed: {substitutionsState.error}</Text>
                    ) : (
                        <Group gap="xs">
                            <Loader size="xs" />
                            <Text size="xs" c="dimmed">Loading the MDP…</Text>
                        </Group>
                    )
                )}
                {substitutions && (
                    <Stack gap="xs">
                        {(substitutionsState.loading || !substitutionsState.fresh) && (
                            <Group gap="xs">
                                <Loader size="xs" />
                                <Text size="xs" c="dimmed">Updating the MDP…</Text>
                            </Group>
                        )}
                        <RotationTimeline rows={substitutions.rows} />
                        <Text size="xs" c="dimmed">
                            {substitutions.blocks} blocks of {substitutions.block_minutes} minutes, 5 players in each block. A light cell is a substitution: the player enters. Bold names start. The number is the minutes.
                        </Text>
                        <Text size="xs">
                            Expected value {substitutions.expected_value.toFixed(2)}.{" "}
                            <Text span size="xs" c="dimmed">MDP solve: {substitutions.states} states, {Math.round(substitutions.seconds * 1000)} ms.</Text>
                        </Text>
                    </Stack>
                )}
            </PanelCard>
        </PageGrid>
        </PlayersGate>
    );
};

export default DecideView;
