import { Alert, Badge, Group, Loader, Stack, Table, Text } from "@mantine/core";
import type { EvaluationPlan, EvaluationResponse } from "../../api/planning";
import PageGrid from "../../components/layout/PageGrid/PageGrid";
import PanelCard from "../../components/PanelCard/PanelCard";
import { signed } from "../../hooks/season/format";
import type { NextGamePlan } from "../../hooks/useNextGame";
import PlayersGate from "./PlayersGate";

const Loading = ({ text }: { text: string }) => (
    <Group gap="xs">
        <Loader size="sm" />
        <Text size="sm" c="dimmed">{text}</Text>
    </Group>
);

const labelOf = (plans: EvaluationPlan[], plan: string | null) => plans.find((item) => item.plan === plan)?.label ?? "";

// One row for each plan. The differences are from the chosen plan.
const ComparisonTable = ({ response }: { response: EvaluationResponse }) => {
    const { plans, best_objective: bestObjective, best_margin: bestMargin } = response;
    const chosen = plans.find((item) => item.plan === "chosen");
    return (
        <Table>
            <Table.Thead>
                <Table.Tr>
                    <Table.Th>Plan</Table.Th>
                    <Table.Th>Plan value</Table.Th>
                    <Table.Th>Diff</Table.Th>
                    <Table.Th>Predicted margin</Table.Th>
                    <Table.Th>Diff</Table.Th>
                    <Table.Th>Limits</Table.Th>
                </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
                {plans.map((item) => (
                    <Table.Tr key={item.plan}>
                        <Table.Td>{item.label}</Table.Td>
                        <Table.Td>
                            <Group gap="xs" wrap="nowrap">
                                {item.objective.toFixed(1)}
                                {item.plan === bestObjective && <Badge size="xs">Best</Badge>}
                            </Group>
                        </Table.Td>
                        <Table.Td>{chosen && item !== chosen ? signed(item.objective - chosen.objective) : ""}</Table.Td>
                        <Table.Td>
                            <Group gap="xs" wrap="nowrap">
                                {signed(item.margin)}
                                {item.plan === bestMargin && <Badge size="xs">Best</Badge>}
                            </Group>
                        </Table.Td>
                        <Table.Td>{chosen && item !== chosen ? signed(item.margin - chosen.margin) : ""}</Table.Td>
                        <Table.Td>{item.limits_met ? <Badge size="xs" variant="light">Met</Badge> : <Badge size="xs" color="red">Breaks a limit</Badge>}</Table.Td>
                    </Table.Tr>
                ))}
            </Table.Tbody>
        </Table>
    );
};

// One row for each player and one minutes column for each plan. A bold name with a dot starts the game in that plan.
const MinutesTable = ({ response }: { response: EvaluationResponse }) => {
    const { plans, players } = response;
    const minutesOf = (plan: EvaluationPlan, id: string) => plan.minutes.find((item) => item.player_id === id)?.minutes ?? 0;
    const rows = players.filter((player) => plans.some((plan) => minutesOf(plan, player.player_id) > 0)).sort((a, b) => (plans[0] ? minutesOf(plans[0], b.player_id) - minutesOf(plans[0], a.player_id) : 0));
    return (
        <Table miw={320}>
            <Table.Thead>
                <Table.Tr>
                    <Table.Th>Player</Table.Th>
                    {plans.map((plan) => (
                        <Table.Th key={plan.plan}>{plan.label}</Table.Th>
                    ))}
                </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
                {rows.map((player) => (
                    <Table.Tr key={player.player_id}>
                        <Table.Td>{player.name} <Text span size="xs" c="dimmed">{player.position}</Text></Table.Td>
                        {plans.map((plan) => (
                            <Table.Td key={plan.plan} fw={plan.starters.includes(player.player_id) ? 700 : undefined}>
                                {minutesOf(plan, player.player_id)}
                                {plan.starters.includes(player.player_id) ? " •" : ""}
                            </Table.Td>
                        ))}
                    </Table.Tr>
                ))}
            </Table.Tbody>
        </Table>
    );
};

// Step 3. The backend scores 3 plans on 2 scores: the plan value and the predicted margin.
const EvaluateContent = ({ plan }: { plan: NextGamePlan }) => {
    const { response, fresh, loading, error } = plan.evaluationState;
    const { winChance } = plan.winChance;
    if (plan.winChance.error) {
        return (
            <Alert color="red" title="The win chance is not available">
                {plan.winChance.error}
            </Alert>
        );
    }
    if (error) {
        return <Text size="sm" c="red">{error}</Text>;
    }
    if (!response || !plan.planCurrent) {
        return <Loading text={plan.winChance.loading ? "Waiting for the win chance" : "Updating the plan…"} />;
    }
    const message = response.lock_error ?? response.error;
    if (message) {
        return (
            <Alert color="red" title="No evaluation">
                {message} Change the locks or run again in step 2.
            </Alert>
        );
    }
    const { plans, best_objective: bestObjective, best_margin: bestMargin } = response;
    return (
        <PageGrid>
            <PanelCard title="Compare the plans" description={`Win chance ${Math.round((response.win_chance ?? winChance?.win_probability ?? 0) * 100)}%, from step 1.`} span={2}>
                <Stack gap="sm">
                    {(loading || !fresh) && <Loading text="Updating the evaluation…" />}
                    <ComparisonTable response={response} />
                    <Text size="sm" c="dimmed">
                        Plan value is the goal of the minutes plan: production x closeness x availability x minutes. The chosen plan has the best value among the plans that meet the limits.
                        Predicted margin comes from the plus-minus lineup model: the game strength from the win chance, plus the plus-minus per 48 minutes of each player ÷ 5 x minutes ÷ 48. The minutes plan does not use it.
                        The scores can choose different plans. The plan value rewards predicted box-score production. The margin rewards players whose team does well when they play.
                    </Text>
                    {bestObjective && bestMargin && bestObjective !== bestMargin && (
                        <Text size="sm">
                            The plans disagree: {labelOf(plans, bestObjective)} has the highest plan value, and {labelOf(plans, bestMargin)} has the best predicted margin.
                        </Text>
                    )}
                </Stack>
            </PanelCard>
            <PanelCard title="Minutes, player by player" description="A bold minutes value with a dot means the player starts in that plan.">
                <MinutesTable response={response} />
            </PanelCard>
        </PageGrid>
    );
};

const EvaluateView = ({ plan }: { plan: NextGamePlan }) => (
    <PlayersGate state={plan.playersState}>
        <EvaluateContent plan={plan} />
    </PlayersGate>
);

export default EvaluateView;
