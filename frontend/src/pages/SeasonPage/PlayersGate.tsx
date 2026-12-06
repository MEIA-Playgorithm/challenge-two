import { Alert, Group, Loader, Text } from "@mantine/core";
import type { ReactNode } from "react";

// Shows the children when the players are loaded. Until then it shows a loader, or the error.
const PlayersGate = ({ state, children }: { state: { loading: boolean; error: string | undefined }; children: ReactNode }) => {
    if (state.error) return <Alert color="red" title="Could not load the players">{state.error}</Alert>;
    if (state.loading) {
        return (
            <Group gap="sm">
                <Loader size="sm" />
                <Text size="sm" c="dimmed">Loading the players and their predictions… (the first time takes about a minute)</Text>
            </Group>
        );
    }
    return <>{children}</>;
};

export default PlayersGate;
