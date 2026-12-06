import { Badge, Button, Group, SimpleGrid, Stack, Text } from "@mantine/core";
import PanelCard from "../../components/PanelCard/PanelCard";
import { formatDate } from "../../hooks/season/dates";
import type { Season } from "../../hooks/useSeason";

// The next game of the replay, with the record and the buttons to plan it or play it.
const NextGameCard = ({ season, onPlan }: { season: Season; onPlan: () => void }) => {
    const next = season.nextGame;
    const record = (
        <SimpleGrid cols={2}>
            <div>
                <Text size="sm" c="dimmed">Record</Text>
                <Text fz={24} fw={600}>{season.wins}-{season.losses}</Text>
            </div>
            <div>
                <Text size="sm" c="dimmed">Games left</Text>
                <Text fz={24} fw={600}>{season.gamesLeft}</Text>
            </div>
        </SimpleGrid>
    );
    if (!next) {
        return (
            <PanelCard title="Season over" description="Every game of the season is played.">
                <Stack gap="sm">
                    {record}
                    <Group>
                        <Button variant="light" onClick={season.restart}>Restart season</Button>
                    </Group>
                </Stack>
            </PanelCard>
        );
    }
    return (
        <PanelCard title={`Next: ${next.home ? "vs" : "at"} ${next.opponent.name}`} description={`Replay date: ${formatDate(next.date)}`}>
            <Stack gap="sm">
                <Badge variant="light" w="fit-content">{next.home ? "Home" : "Away"}</Badge>
                {record}
                <Group>
                    <Button variant="light" onClick={onPlan}>Plan this game</Button>
                    <Button variant="default" onClick={season.playNextGame}>Play next game</Button>
                    {season.gamesLeft < season.games.length && <Button variant="subtle" onClick={season.restart}>Restart</Button>}
                </Group>
            </Stack>
        </PanelCard>
    );
};

export default NextGameCard;
