import { Alert, Group, Loader, SegmentedControl, Stack, Text } from "@mantine/core";
import { useState } from "react";
import type { NextGamePlan } from "../../hooks/useNextGame";
import RotationTimeline, { type TimelineRow } from "./RotationTimeline";

const policyViews = [
    { value: "mdp", label: "MDP" },
    { value: "fixed", label: "Fixed timeline" },
];

const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

// The timeline of the Minutes card. The MDP chooses the 5 players of each block. While it loads, the fixed timeline
// built in the browser stays as a placeholder.
const SubstitutionsTimeline = ({ plan, placeholder }: { plan: NextGamePlan; placeholder: TimelineRow[] | undefined }) => {
    const { substitutions, substitutionsMessage, substitutionsState } = plan;
    const [policy, setPolicy] = useState("mdp");
    const [context, setContext] = useState("balanced");

    if (!substitutions) {
        return (
            <Stack gap="xs">
                {substitutionsMessage && <Alert color="red" title="No MDP plan">{substitutionsMessage}</Alert>}
                <Group gap="xs">
                    {substitutionsMessage ? (
                        <Text size="xs" c="dimmed">Fixed timeline (browser)</Text>
                    ) : substitutionsState.error ? (
                        <Text size="xs" c="red">The MDP failed: {substitutionsState.error}</Text>
                    ) : (
                        <>
                            <Loader size="xs" />
                            <Text size="xs" c="dimmed">Fixed timeline (loading the MDP…)</Text>
                        </>
                    )}
                </Group>
                {placeholder && <RotationTimeline rows={placeholder} />}
            </Stack>
        );
    }

    const { policies, simulated_gain: gain } = substitutions;
    const path = substitutions.pathRows.find((item) => item.context === context) ?? substitutions.pathRows[0];
    const rows = policy === "mdp" ? path?.rows : substitutions.fixedRows;
    const value = (name: string) => policies.find((item) => item.policy === name)?.expected_value;
    const show = (number: number | undefined) => (number === undefined ? "n/a" : number.toFixed(2));
    const noGain = gain.low <= 0 && gain.high >= 0;

    return (
        <Stack gap="xs">
            <Group justify="space-between" wrap="wrap">
                <SegmentedControl size="xs" aria-label="Timeline policy" data={policyViews} value={policy} onChange={setPolicy} />
                <SegmentedControl
                    size="xs"
                    aria-label="Game context"
                    disabled={policy !== "mdp"}
                    data={substitutions.contexts.map((item) => ({ value: item, label: capital(item) }))}
                    value={path?.context ?? context}
                    onChange={setContext}
                />
            </Group>
            {(substitutionsState.loading || !substitutionsState.fresh) && (
                <Group gap="xs">
                    <Loader size="xs" />
                    <Text size="xs" c="dimmed">Updating the MDP…</Text>
                </Group>
            )}
            {rows && <RotationTimeline rows={rows} />}
            <Text size="xs" c="dimmed">
                {policy === "mdp" ? `The MDP lineups if the ${path?.context ?? context} context held the whole game. ` : "The fixed timeline. "}
                {substitutions.blocks} blocks of {substitutions.block_minutes} minutes, 5 players in each block. A light cell is a substitution: the player enters. Bold names start. The number is the minutes.
            </Text>
            <Text size="xs">
                Expected value: MDP {show(value("mdp"))}, fixed {show(value("fixed"))}, greedy {show(value("greedy"))}.{" "}
                {noGain
                    ? "No measurable gain over the fixed timeline"
                    : `Simulated gain of the MDP over the fixed timeline: ${gain.mean.toFixed(2)} (95% interval ${gain.low.toFixed(2)} to ${gain.high.toFixed(2)})`}
                {` on ${gain.paths} paths. `}
                <Text span size="xs" c="dimmed">MDP solve: {substitutions.states} states, {Math.round(substitutions.seconds * 1000)} ms.</Text>
            </Text>
        </Stack>
    );
};

export default SubstitutionsTimeline;
