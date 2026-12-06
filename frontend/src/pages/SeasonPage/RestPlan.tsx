import { Alert, Badge, Group, Loader, ScrollArea, Stack, Text, Tooltip } from "@mantine/core";
import type { RestResponse } from "../../api/planning";
import { teamName } from "../../config/teams";
import classes from "./RestPlan.module.css";

type RestState = { response: RestResponse | undefined; fresh: boolean; loading: boolean; error: string | undefined };

// "2025-10-27" as "Oct 27". The date has no time zone, so it is read as UTC.
const shortDate = (date: string) => new Date(date).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });

// The last word of the team name, for example "Celtics".
const shortName = (teamId: string) => teamName(teamId).split(" ").pop();

// The rest plan of the Minutes card. A mint cell means the player plays that game. An empty cell means he rests.
const RestPlan = ({ state }: { state: RestState }) => {
    const { response, fresh, loading, error } = state;
    if (!response) {
        return error ? <Text size="xs" c="red">The rest plan failed: {error}</Text> : (
            <Group gap="xs">
                <Loader size="xs" />
                <Text size="xs" c="dimmed">Planning the next games…</Text>
            </Group>
        );
    }
    const message = response.lock_error ?? response.error;
    if (message) return <Alert color="red" title="No rest plan">{message}</Alert>;

    const { games, players, objective, baseline_objective: baseline } = response;
    const gain = baseline === null ? undefined : Number((objective - baseline).toFixed(2));
    return (
        <Stack gap="xs">
            {(loading || !fresh) && (
                <Group gap="xs">
                    <Loader size="xs" />
                    <Text size="xs" c="dimmed">Updating the rest plan…</Text>
                </Group>
            )}
            {error && <Text size="xs" c="red">The rest plan failed: {error}</Text>}
            <ScrollArea.Autosize mah={260}>
                <div className={classes.row}>
                    <span />
                    {games.map((game) => (
                        <Stack key={game.game_id} gap={0} align="center">
                            <Text size="xs" fw={600}>{shortDate(game.date)}</Text>
                            <Text size="xs" c="dimmed">{game.home ? "vs" : "@"} {shortName(game.opponent_id)}</Text>
                            <Text size="xs" c="dimmed">{Math.round(game.win_chance * 100)}%</Text>
                            {game.back_to_back && <Badge size="xs" variant="light">B2B</Badge>}
                        </Stack>
                    ))}
                </div>
                {players.map((player) => (
                    <div key={player.player_id} className={classes.row}>
                        <Group gap={4} wrap="nowrap">
                            <Text size="xs" truncate>{player.name}</Text>
                            <Text size="xs" c="dimmed">{player.position}</Text>
                            {player.load_managed && (
                                <Tooltip label={`Load managed: ${player.reason ?? "rest"}. He plays at most one night of each back-to-back.`} multiline w={220}>
                                    <Badge size="xs" color="yellow" variant="light">Load</Badge>
                                </Tooltip>
                            )}
                        </Group>
                        {games.map((game, i) => (
                            <div
                                key={game.game_id}
                                aria-label={`${player.name} ${shortDate(game.date)}: ${player.plays[i] ? "plays" : "rests"}`}
                                className={player.plays[i] ? `${classes.cell} ${classes.play}` : classes.cell}
                            />
                        ))}
                    </div>
                ))}
            </ScrollArea.Autosize>
            <Text size="xs" c="dimmed">Advice for the next games. To rest a player in the next game, lock him Out. A mint cell is a game he plays.</Text>
            <Text size="xs">
                0/1 linear programming: value {objective.toFixed(1)}{" "}
                {gain === undefined ? "(the baseline breaks a rule)" : gain === 0 ? "(same as the baseline)" : `vs ${baseline?.toFixed(1)} for the baseline (${gain > 0 ? "+" : ""}${gain.toFixed(2)})`}.{" "}
                Back-to-back rests for load-managed players: {response.back_to_back_rests}.{" "}
                <Text span size="xs" c="dimmed">Solve: {Math.round(response.seconds * 1000)} ms.</Text>
            </Text>
        </Stack>
    );
};

export default RestPlan;
