import { Group, Select, Text } from "@mantine/core";
import { teamOptions } from "../../config/teams";
import useMyTeam from "../../hooks/useMyTeam";

// The team of the coach. Every page uses it.
const TeamSelect = () => {
    const { teamId, setTeamId } = useMyTeam();
    return (
        <Group gap="xs" wrap="nowrap">
            <Text size="sm" c="dimmed" visibleFrom="md">Your team</Text>
            <Select
                aria-label="Your team"
                size="xs"
                w={190}
                data={teamOptions}
                value={teamId}
                onChange={(value) => value && setTeamId(value)}
                searchable
                allowDeselect={false}
            />
        </Group>
    );
};

export default TeamSelect;
