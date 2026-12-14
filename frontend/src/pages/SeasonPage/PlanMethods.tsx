import { Badge, Group, Stack, Table, Text } from "@mantine/core";
import type { GamePlan } from "../../api/planning";

const ms = (seconds: number) => `${Math.round(seconds * 1000)} ms`;

// The 2 methods on the same problem: the exact 0/1 linear program (the plan in use) and the genetic algorithm.
const PlanMethods = ({ exact, genetic, gap }: { exact: GamePlan | null; genetic: GamePlan | null; gap: number | null }) => (
    <Stack gap={4}>
        <Table miw={280} horizontalSpacing="xs">
            <Table.Thead>
                <Table.Tr>
                    <Table.Th>Method</Table.Th>
                    <Table.Th>Value</Table.Th>
                    <Table.Th>Time</Table.Th>
                    <Table.Th>Limits</Table.Th>
                </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
                {exact && (
                    <Table.Tr>
                        <Table.Td>
                            <Group gap={4} wrap="nowrap">
                                <Text size="sm">Linear program</Text>
                                <Badge size="xs" variant="light">In use</Badge>
                            </Group>
                        </Table.Td>
                        <Table.Td>{exact.objective.toFixed(1)}</Table.Td>
                        <Table.Td>{ms(exact.seconds)}</Table.Td>
                        <Table.Td><Badge size="xs" color="mint">Optimal</Badge></Table.Td>
                    </Table.Tr>
                )}
                {genetic && (
                    <Table.Tr>
                        <Table.Td><Text size="sm">Genetic algorithm</Text></Table.Td>
                        <Table.Td>{genetic.objective.toFixed(1)}</Table.Td>
                        <Table.Td>{ms(genetic.seconds)}</Table.Td>
                        <Table.Td>
                            <Badge size="xs" color={genetic.feasible ? "mint" : "red"} variant="light">{genetic.feasible ? "Met" : "Broken"}</Badge>
                        </Table.Td>
                    </Table.Tr>
                )}
            </Table.Tbody>
        </Table>
        <Text size="xs" c="dimmed">
            {gap === null
                ? "No gap: a plan breaks a limit."
                : gap === 0
                  ? "The genetic algorithm found the optimum."
                  : `The genetic algorithm is ${(gap * 100).toFixed(1)}% below the optimum of the linear program.`}
        </Text>
    </Stack>
);

export default PlanMethods;
