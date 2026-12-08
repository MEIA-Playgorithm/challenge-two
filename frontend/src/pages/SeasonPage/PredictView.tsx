import { Alert, Badge, Group, Loader, Progress, SegmentedControl, Stack, Table, Text } from "@mantine/core";
import { useState } from "react";
import PageGrid from "../../components/layout/PageGrid/PageGrid";
import PanelCard from "../../components/PanelCard/PanelCard";
import type { NextGamePlan } from "../../hooks/useNextGame";
import { signed, withRange } from "../../hooks/season/format";
import PlayersGate from "./PlayersGate";

const views = [
    { value: "players", label: "Players" },
    { value: "matchup", label: "Matchup" },
];

const MatchupTable = ({ plan }: { plan: NextGamePlan }) => {
    const ours = plan.matchupRows.reduce((sum, row) => sum + (row.ours?.production ?? 0), 0);
    const theirs = plan.matchupRows.reduce((sum, row) => sum + (row.theirs?.production ?? 0), 0);
    return (
        <Table miw={560}>
            <Table.Thead>
                <Table.Tr>
                    <Table.Th>Pos</Table.Th>
                    <Table.Th>Our likely starter</Table.Th>
                    <Table.Th>Prod</Table.Th>
                    <Table.Th>{plan.opponentName} likely starter</Table.Th>
                    <Table.Th>Prod</Table.Th>
                    <Table.Th>Edge</Table.Th>
                </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
                {plan.matchupRows.map((row, i) => (
                    <Table.Tr key={i}>
                        <Table.Td>{row.slot}</Table.Td>
                        <Table.Td>{row.ours?.player.name ?? "–"}</Table.Td>
                        <Table.Td>{row.ours?.production.toFixed(1) ?? "–"}</Table.Td>
                        <Table.Td>{row.theirs?.player.name ?? "–"}</Table.Td>
                        <Table.Td>{row.theirs?.production.toFixed(1) ?? "–"}</Table.Td>
                        <Table.Td c={row.edge >= 0 ? "mint" : "red"}>{signed(row.edge)}</Table.Td>
                    </Table.Tr>
                ))}
                <Table.Tr fw={600}>
                    <Table.Td>Total</Table.Td>
                    <Table.Td />
                    <Table.Td>{ours.toFixed(1)}</Table.Td>
                    <Table.Td />
                    <Table.Td>{theirs.toFixed(1)}</Table.Td>
                    <Table.Td c={ours >= theirs ? "mint" : "red"}>{signed(ours - theirs)}</Table.Td>
                </Table.Tr>
            </Table.Tbody>
        </Table>
    );
};

// Step 1. The ML layer only predicts: the win chance and the stats of each player.
const PredictView = ({ plan }: { plan: NextGamePlan }) => {
    const { prediction } = plan;
    const { winChance, loading, error } = plan.winChance;
    const percent = winChance ? Math.round(winChance.win_probability * 100) : 0;
    const [view, setView] = useState("players");
    return (
        <PageGrid>
            <PanelCard title="Win chance" description="Prediction for the next game.">
                <Stack gap="md">
                    {error && <Alert color="red" title="Could not load the win chance">{error}</Alert>}
                    {loading && (
                        <Group gap="sm">
                            <Loader size="sm" />
                            <Text size="sm" c="dimmed">Predicting… (the first time takes about a minute)</Text>
                        </Group>
                    )}
                    {winChance && (
                        <Stack gap="xs">
                            <Text fz={48} fw={600} lh={1}>{percent}%</Text>
                            <Progress value={percent} aria-label="Win chance" />
                            <Text size="sm" c="dimmed">{winChance.technique}</Text>
                        </Stack>
                    )}
                    <Alert variant="light" title="Not linked to the lineup">
                        The win chance does not depend on who plays. It uses the opponent, the home court, the recent results, the strength of the opponents faced and last season.
                    </Alert>
                </Stack>
            </PanelCard>
            <PanelCard
                title={view === "players" ? "Player predictions" : "Matchup"}
                description={
                    view === "players"
                        ? "Predicted points, rebounds and assists. The range in brackets is the likely low and high. A player with the average badge has no model input, so his average is the prediction. Plays: the chance that the player plays, from the availability model."
                        : "The likely starters of both teams, position by position. Edge is our production minus theirs (points + 1.2 rebounds + 1.5 assists)."
                }
                span={2}
            >
                <Stack gap="sm">
                    <SegmentedControl aria-label="Prediction view" data={views} value={view} onChange={setView} />
                    <PlayersGate state={plan.playersState}>
                    {view === "players" ? (
                        <Table miw={480}>
                            <Table.Thead>
                                <Table.Tr>
                                    <Table.Th>Player</Table.Th>
                                    <Table.Th>Pos</Table.Th>
                                    <Table.Th>Pts</Table.Th>
                                    <Table.Th>Reb</Table.Th>
                                    <Table.Th>Ast</Table.Th>
                                    <Table.Th>Plays</Table.Th>
                                </Table.Tr>
                            </Table.Thead>
                            <Table.Tbody>
                                {prediction.players.map((item) => (
                                    <Table.Tr key={item.player.id}>
                                        <Table.Td>
                                            <Group gap="xs" wrap="nowrap">
                                                {item.player.name}
                                                {item.source === "average" && <Badge size="xs" variant="light">average</Badge>}
                                            </Group>
                                        </Table.Td>
                                        <Table.Td>{item.player.position}</Table.Td>
                                        <Table.Td>{item.spread ? withRange(item.points, item.spread.points) : item.points.toFixed(1)}</Table.Td>
                                        <Table.Td>{item.spread ? withRange(item.rebounds, item.spread.rebounds) : item.rebounds.toFixed(1)}</Table.Td>
                                        <Table.Td>{item.spread ? withRange(item.assists, item.spread.assists) : item.assists.toFixed(1)}</Table.Td>
                                        <Table.Td c={item.availability < 0.5 ? "dimmed" : undefined}>
                                            <Group gap="xs" wrap="nowrap">
                                                {Math.round(item.availability * 100)}%
                                                {item.availability < 0.5 && <Badge size="xs" color="yellow" variant="light">Doubtful</Badge>}
                                            </Group>
                                        </Table.Td>
                                    </Table.Tr>
                                ))}
                                {prediction.missing.map((player) => (
                                    <Table.Tr key={player.id} c="dimmed">
                                        <Table.Td>{player.name}</Table.Td>
                                        <Table.Td>{player.position}</Table.Td>
                                        <Table.Td colSpan={4}>No earlier game</Table.Td>
                                    </Table.Tr>
                                ))}
                            </Table.Tbody>
                        </Table>
                    ) : (
                        <MatchupTable plan={plan} />
                    )}
                    </PlayersGate>
                </Stack>
            </PanelCard>
        </PageGrid>
    );
};

export default PredictView;
