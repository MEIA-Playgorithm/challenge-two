import { Alert, Badge, Button, Group, Loader, Progress, SegmentedControl, Select, Stack, Table, Text, Tooltip } from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import { useState } from "react";
import PageGrid from "../../components/layout/PageGrid/PageGrid";
import PanelCard from "../../components/PanelCard/PanelCard";
import type { Lock } from "../../api/planning";
import type { NextGamePlan } from "../../hooks/useNextGame";
import ComparisonsModal from "./ComparisonsModal";
import RestPlan from "./RestPlan";
import PlayersGate from "./PlayersGate";
import SubstitutionsTimeline from "./SubstitutionsTimeline";

const lockOptions = [
    { value: "auto", label: "Auto" },
    { value: "starter", label: "Starter" },
    { value: "out", label: "Out" },
];

const minutesViews = [
    { value: "timeline", label: "Timeline" },
    { value: "minutes", label: "Minutes" },
    { value: "rest", label: "Next games" },
];

// Step 2. The decision layer only decides. It uses the predictions of step 1.
const DecideView = ({ plan }: { plan: NextGamePlan }) => {
    const { ranking, weights, criteria, decision, lockError, minutesLockError, comparisons } = plan;
    const nameOf = (key: string) => criteria?.criteria.find((item) => item.key === key)?.label ?? (key === "availability" ? "Availability (not a criterion)" : key);
    const [editing, editor] = useDisclosure(false);
    const [view, setView] = useState("timeline");
    return (
        <PlayersGate state={plan.playersState}>
        <PageGrid>
            <PanelCard title="Criteria weights" description="AHP turns your pair comparisons into weights. Pick a preset or edit the comparisons.">
                {!criteria || !comparisons ? (
                    <Text size="sm" c="dimmed">{plan.criteriaError ?? "Loading the criteria..."}</Text>
                ) : (
                    <Stack gap="md">
                        <SegmentedControl fullWidth size="xs" aria-label="Coach preset" data={plan.presetOptions} value={plan.preset} onChange={plan.setPreset} />
                        <Button size="xs" variant="default" onClick={editor.open}>Edit the comparisons</Button>
                        {criteria.criteria.map((criterion, i) => (
                            <Stack key={criterion.key} gap={2}>
                                <Group justify="space-between">
                                    <Tooltip label={criterion.hint} multiline w={240}>
                                        <Text size="sm" fw={500}>{criterion.label}</Text>
                                    </Tooltip>
                                    <Text size="sm" c="dimmed">{weights ? `${Math.round(weights[i] * 100)}%` : "..."}</Text>
                                </Group>
                                <Progress value={weights ? weights[i] * 100 : 0} aria-label={`Weight of ${criterion.label}`} />
                            </Stack>
                        ))}
                        {plan.consistent !== undefined && plan.consistencyRatio !== undefined && (
                            <Group gap="xs">
                                <Badge color={plan.consistent ? "mint" : "yellow"}>Consistency ratio {plan.consistencyRatio.toFixed(2)}</Badge>
                                <Text size="xs" c={plan.consistent ? "dimmed" : "yellow"}>
                                    {plan.consistent ? "Consistent (under 0.1)." : "Inconsistent: revise the comparisons"}
                                </Text>
                            </Group>
                        )}
                        {plan.correlations.correlations ? (
                            <Tooltip
                                multiline
                                w={260}
                                label={plan.correlations.correlations.correlations.map((item) => `${nameOf(item.a)} vs ${nameOf(item.b)}: r = ${item.r.toFixed(2)}`).join("; ")}
                            >
                                <Text size="xs" c="dimmed">Criteria that move together count twice. Hover for the correlations.</Text>
                            </Tooltip>
                        ) : (
                            <Text size="xs" c="dimmed">{plan.correlations.failed ? "Correlations unavailable" : "Checking the criteria…"}</Text>
                        )}
                        {!lockError && plan.startingFive.length > 0 && (
                            <Stack gap={4}>
                                <Text size="sm" fw={500}>Starting five</Text>
                                <Group gap="xs">
                                    {plan.startingFive.map((starter) => (
                                        <Group key={starter.id} gap={4} wrap="nowrap">
                                            <Text size="xs" c="dimmed">{starter.slot}</Text>
                                            <Text size="sm">{starter.name}</Text>
                                            {starter.offPosition && <Badge size="xs" color="yellow" variant="light">{starter.position} at {starter.slot}</Badge>}
                                        </Group>
                                    ))}
                                </Group>
                                {plan.starting && (
                                    <Text size="xs" c="dimmed">
                                        Assignment problem (linear programming). Value {plan.starting.objective.toFixed(2)} (closeness × position fit; off position counts ×{plan.starting.off_position_fit}) vs {plan.starting.greedy_objective.toFixed(2)} for the greedy fill.
                                    </Text>
                                )}
                            </Stack>
                        )}
                        <ComparisonsModal opened={editing} onClose={editor.close} criteria={criteria.criteria} comparisons={comparisons} onChange={plan.setPair} />
                    </Stack>
                )}
            </PanelCard>
            <PanelCard title="TOPSIS ranking" description="Closeness 1 is the best mix. Bold names start. Hover a name for position and age. Lock: Starter must start, Out cannot play.">
                {plan.rankingState.loading && (
                    <Group gap="xs" mb="sm">
                        <Loader size="xs" />
                        <Text size="xs" c="dimmed">Updating the ranking…</Text>
                    </Group>
                )}
                {plan.rankingState.error && <Alert color="red" mb="sm" title="The ranking failed">{plan.rankingState.error}</Alert>}
                <Table miw={380} horizontalSpacing="xs">
                    <Table.Thead>
                        <Table.Tr>
                            <Table.Th>Player</Table.Th>
                            {criteria?.criteria.map((criterion) => (
                                <Table.Th key={criterion.key} title={criterion.hint}>{criterion.label}</Table.Th>
                            ))}
                            <Table.Th>Close</Table.Th>
                            <Table.Th>Lock</Table.Th>
                        </Table.Tr>
                    </Table.Thead>
                    <Table.Tbody>
                        {ranking.map((item) => {
                            const player = item.prediction.player;
                            return (
                                <Table.Tr key={player.id}>
                                    <Table.Td>
                                        <Group gap={4} wrap="nowrap">
                                            <Text size="sm" fw={item.starter ? 600 : 400} truncate maw={110} title={`${player.name}, ${player.position}, age ${player.age ?? "unknown"}`}>
                                                {player.name}
                                            </Text>
                                            {!item.canStart && plan.locks[player.playerId] !== "out" && (
                                                <Tooltip
                                                    multiline
                                                    w={220}
                                                    label={`Plays chance ${Math.round(item.availability * 100)}%. Under ${Math.round(plan.availabilityThreshold * 100)}% he cannot start unless locked as Starter.`}
                                                >
                                                    <Badge size="xs" color="yellow" variant="light">Doubtful</Badge>
                                                </Tooltip>
                                            )}
                                        </Group>
                                    </Table.Td>
                                    {item.values.map((value, i) => (
                                        <Table.Td key={criteria?.criteria[i]?.key ?? i}>{Number(value.toFixed(2))}</Table.Td>
                                    ))}
                                    <Table.Td>{item.closeness.toFixed(2)}</Table.Td>
                                    <Table.Td>
                                        <Select
                                            size="xs"
                                            w={84}
                                            aria-label={`Lock ${player.name}`}
                                            data={lockOptions}
                                            value={plan.locks[player.playerId] ?? "auto"}
                                            onChange={(value) => plan.setLock(player.playerId, value === "starter" || value === "out" ? (value as Lock) : undefined)}
                                            allowDeselect={false}
                                        />
                                    </Table.Td>
                                </Table.Tr>
                            );
                        })}
                    </Table.Tbody>
                </Table>
            </PanelCard>
            <PanelCard
                title="Minutes"
                description={
                    decision
                        ? `${decision.limits.total} minutes in steps of ${decision.limits.step}. Each player plays 0 or ${decision.limits.min_player}-${decision.limits.max_player}. Starters play at least ${decision.limits.min_starter}. ${decision.limits.min_rotation}-${decision.limits.max_rotation} players. Tired players: at most ${decision.limits.max_tired}.`
                        : "0/1 linear programming plans the minutes."
                }
            >
                {!decision ? (
                    minutesLockError ? (
                        <Alert color="red" title="No minutes plan">{minutesLockError}</Alert>
                    ) : (
                        <Text size="sm" c="dimmed">{plan.minutesState.error ?? "Planning the minutes..."}</Text>
                    )
                ) : (
                    <Stack gap="md">
                        {(plan.minutesState.loading || !plan.planCurrent) && (
                            <Group gap="xs">
                                <Loader size="xs" />
                                <Text size="xs" c="dimmed">Updating the minutes…</Text>
                            </Group>
                        )}
                        <Group gap="xs">
                            <Text size="sm">Value {decision.used.objective.toFixed(1)}, solved in {Math.round(decision.used.seconds * 1000)} ms ({decision.rotation} players)</Text>
                            <Badge size="sm" color={decision.limitsMet ? "mint" : "red"}>{decision.limitsMet ? "All limits met" : "Limits broken"}</Badge>
                        </Group>
                        <SegmentedControl aria-label="Minutes view" data={minutesViews} value={view} onChange={setView} />
                        {view === "timeline" ? (
                            decision.timeline || plan.substitutions ? (
                                <SubstitutionsTimeline plan={plan} placeholder={decision.timeline} />
                            ) : (
                                <Alert color="red" title="No timeline">The plan breaks a limit, so it cannot become a rotation. Change the locks.</Alert>
                            )
                        ) : view === "rest" ? (
                            <RestPlan state={plan.restState} />
                        ) : (
                            <>
                                <Table miw={300}>
                                    <Table.Thead>
                                        <Table.Tr>
                                            <Table.Th>Player</Table.Th>
                                            <Table.Th>Min</Table.Th>
                                        </Table.Tr>
                                    </Table.Thead>
                                    <Table.Tbody>
                                        {decision.rows.map((row) => (
                                            <Table.Tr key={row.id}>
                                                <Table.Td>
                                                    <Group gap="xs" wrap="nowrap">
                                                        {row.name}
                                                        {row.tired && <Badge size="xs" color="red" variant="light">Tired</Badge>}
                                                    </Group>
                                                </Table.Td>
                                                <Table.Td>{row.minutes}</Table.Td>
                                            </Table.Tr>
                                        ))}
                                    </Table.Tbody>
                                </Table>
                            </>
                        )}
                    </Stack>
                )}
            </PanelCard>
        </PageGrid>
        </PlayersGate>
    );
};

export default DecideView;
