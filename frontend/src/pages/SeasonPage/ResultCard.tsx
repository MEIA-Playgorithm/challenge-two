import { Badge, Button, Group, Stack, Text, Tooltip } from "@mantine/core";
import PanelCard from "../../components/PanelCard/PanelCard";
import type { Game } from "../../data/season";
import { formatDate } from "../../hooks/season/dates";
import type { Season } from "../../hooks/useSeason";

// The result of one game. A real result is read-only.
const ResultCard = ({ game, season, onPlan, onReview, onReplay }: { game: Game; season: Season; onPlan: () => void; onReview: () => void; onReplay: () => void }) => {
    const result = season.results[game.id];
    const isNext = game === season.nextGame;
    return (
        <PanelCard title={`${game.home ? "vs" : "at"} ${game.opponent.name}`} description={formatDate(game.date)}>
            <Stack gap="sm">
                <Group gap="xs">
                    <Badge variant="light">{game.home ? "Home" : "Away"}</Badge>
                    {isNext && <Badge>Next game</Badge>}
                </Group>
                {result && (
                    <Text>
                        {season.team.name} {result.us} - {result.them} {game.opponent.code}
                    </Text>
                )}
                <Group>
                    {isNext && <Button variant="light" onClick={onPlan}>Plan this game</Button>}
                    {result && <Button variant="light" onClick={onReview}>Review</Button>}
                    {!result && !isNext && (
                        <Tooltip label="Make this game the next game. Earlier games show their real result." multiline w={240}>
                            <Button variant="light" onClick={onReplay}>Jump to this game</Button>
                        </Tooltip>
                    )}
                </Group>
            </Stack>
        </PanelCard>
    );
};

export default ResultCard;
