import { Alert, Badge, Button, Group, Loader, SimpleGrid, Table, Text } from "@mantine/core";
import PageGrid from "../../components/layout/PageGrid/PageGrid";
import PanelCard from "../../components/PanelCard/PanelCard";
import Stat from "../../components/Stat/Stat";
import type { Game } from "../../data/season";
import type { Result } from "../../hooks/season/status";
import { formatDate } from "../../hooks/season/dates";
import { signed } from "../../hooks/season/format";
import useGameReview from "../../hooks/useGameReview";
import type { Season } from "../../hooks/useSeason";

const STATS = [
    { key: "points", label: "Pts" },
    { key: "rebounds", label: "Reb" },
    { key: "assists", label: "Ast" },
] as const;

// The review of a played game: what the models predicted before the game against what happened.
const ReviewView = ({ season, game, result, onBack }: { season: Season; game: Game; result: Result; onBack: () => void }) => {
    const { review, loading, error, chance, winChance } = useGameReview(season, game);
    const won = result.us > result.them;
    const predictedWin = chance === undefined ? undefined : chance >= 0.5;
    const chanceText = winChance.error ? "Not available" : chance === undefined ? "Loading" : `${Math.round(chance * 100)}%`;
    return (
        <>
            <Group gap="xs">
                <Button variant="light" onClick={onBack}>← Back to calendar</Button>
                <Text fw={600} size="lg">Review: {game.home ? "vs" : "@"} {game.opponent.name}</Text>
                <Badge size="lg" variant="outline">{formatDate(game.date)}</Badge>
                <Badge size="lg" variant="light">{game.home ? "Home" : "Away"}</Badge>
            </Group>
            <SimpleGrid cols={{ base: 2, md: 5 }}>
                <Stat
                    label="Win chance before the game"
                    value={chanceText}
                    hint={winChance.error ?? (predictedWin === undefined ? "Waiting for the win chance" : `The model expected a ${predictedWin ? "win" : "loss"}`)}
                />
                <Stat
                    label="Result"
                    value={`${won ? "W" : "L"} ${result.us}-${result.them}`}
                    hint={predictedWin === undefined ? "Waiting for the win chance" : won === predictedWin ? "The model was right" : "The model was wrong"}
                />
                <Stat label="Margin: predicted / actual" value={`${review?.predictedMargin === undefined ? "–" : signed(review.predictedMargin)} / ${signed(result.us - result.them, 0)}`} hint="Predicted for the default plan" />
                <Stat
                    label="Mean absolute error"
                    value={review?.hasError ? review.meanError.toFixed(2) : "–"}
                    hint={review?.hasError ? `Pts ${review.errors.points.toFixed(1)}, reb ${review.errors.rebounds.toFixed(1)}, ast ${review.errors.assists.toFixed(1)}` : "Players with a prediction who played"}
                />
                <Stat
                    label="Availability accuracy"
                    value={review && review.availabilityTotal > 0 ? `${Math.round((review.availabilityHits / review.availabilityTotal) * 100)}%` : "–"}
                    hint={review && review.availabilityTotal > 0 ? `${review.availabilityHits} of ${review.availabilityTotal} right. Always 'plays': ${Math.round((review.availabilityPlayed / review.availabilityTotal) * 100)}%` : "Waiting for the players"}
                />
            </SimpleGrid>
            <PageGrid>
                <PanelCard
                    title="Players: predicted against the box score"
                    description={`${review?.technique ?? "The model"}, trained only on the games before this one. Error is the absolute gap. A player who sat out, or had no earlier game, has no error.`}
                    span={3}
                >
                    {error ? (
                        <Alert color="red" title="Could not load the players">{error}</Alert>
                    ) : loading || !review ? (
                        <Group gap="sm">
                            <Loader size="sm" />
                            <Text size="sm" c="dimmed">Loading the predictions and the box score… (the first time takes about a minute)</Text>
                        </Group>
                    ) : (
                    <Table miw={800}>
                        <Table.Thead>
                            <Table.Tr>
                                <Table.Th>Player</Table.Th>
                                <Table.Th>Pos</Table.Th>
                                <Table.Th>Min</Table.Th>
                                <Table.Th>Plays pred / act</Table.Th>
                                {STATS.map((stat) => (
                                    <Table.Th key={stat.key}>{stat.label} pred / act / err</Table.Th>
                                ))}
                            </Table.Tr>
                        </Table.Thead>
                        <Table.Tbody>
                            {review.rows.map((row) => (
                                <Table.Tr key={row.id}>
                                    <Table.Td>{row.name}</Table.Td>
                                    <Table.Td>{row.position ?? "–"}</Table.Td>
                                    <Table.Td>{row.played ? row.minutes : "DNP"}</Table.Td>
                                    <Table.Td>{`${row.availability === undefined ? "–" : `${Math.round(row.availability * 100)}%`} / ${row.played ? "yes" : "no"}`}</Table.Td>
                                    {STATS.map((stat) => (
                                        <Table.Td key={stat.key}>
                                            {`${row.predicted?.[stat.key].toFixed(1) ?? "–"} / ${row.played ? row.actual[stat.key].toFixed(0) : "-"} / ${row.error?.[stat.key].toFixed(1) ?? "-"}`}
                                        </Table.Td>
                                    ))}
                                </Table.Tr>
                            ))}
                        </Table.Tbody>
                    </Table>
                    )}
                </PanelCard>
            </PageGrid>
        </>
    );
};

export default ReviewView;
