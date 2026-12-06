import { Alert, Center, Loader, Stack, Table, Text } from "@mantine/core";
import type { RosterState } from "../../hooks/useSeasonRoster";

// The real players of the team before the replay date.
const RosterTable = ({ state, teamName }: { state: RosterState; teamName: string }) => {
    const { roster, loading, error } = state;
    if (error !== undefined) {
        return <Alert color="red" title="Could not load the roster">{error}</Alert>;
    }
    if (roster === undefined) {
        return (
            <Center py="xl">
                <Stack align="center" gap="sm">
                    <Loader />
                    <Text c="dimmed">Loading the roster… (the first time takes about a minute)</Text>
                </Stack>
            </Center>
        );
    }
    return (
        <Stack gap="sm">
            <Text size="sm" c="dimmed">Players who played for {teamName} before {roster.before}{loading ? " (updating…)" : ""}</Text>
            {roster.players.length === 0 ? (
                <Text c="dimmed">No game played yet.</Text>
            ) : (
                <Table stickyHeader>
                    <Table.Thead>
                        <Table.Tr>
                            <Table.Th>Player</Table.Th>
                            <Table.Th>Pos</Table.Th>
                            <Table.Th ta="right">GP</Table.Th>
                            <Table.Th ta="right">GS</Table.Th>
                            <Table.Th ta="right">MIN</Table.Th>
                            <Table.Th ta="right">PTS</Table.Th>
                            <Table.Th ta="right">REB</Table.Th>
                            <Table.Th ta="right">AST</Table.Th>
                        </Table.Tr>
                    </Table.Thead>
                    <Table.Tbody>
                        {roster.players.map((player) => (
                            <Table.Tr key={player.player_id}>
                                <Table.Td>{player.name}</Table.Td>
                                <Table.Td>{player.position ?? "-"}</Table.Td>
                                <Table.Td ta="right">{player.games}</Table.Td>
                                <Table.Td ta="right">{player.starts}</Table.Td>
                                <Table.Td ta="right">{player.minutes.toFixed(1)}</Table.Td>
                                <Table.Td ta="right">{player.points.toFixed(1)}</Table.Td>
                                <Table.Td ta="right">{player.rebounds.toFixed(1)}</Table.Td>
                                <Table.Td ta="right">{player.assists.toFixed(1)}</Table.Td>
                            </Table.Tr>
                        ))}
                    </Table.Tbody>
                </Table>
            )}
        </Stack>
    );
};

export default RosterTable;
