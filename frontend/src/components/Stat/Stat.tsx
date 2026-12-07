import { Card, Text } from "@mantine/core";

type StatProps = { label: string; value: string; hint?: string };

// A small card with a big number and a small label above it.
const Stat = ({ label, value, hint }: StatProps) => (
    <Card padding="md">
        <Text size="sm" c="dimmed">{label}</Text>
        <Text fz={28} fw={600} truncate>{value}</Text>
        {hint && <Text size="xs" c="dimmed" truncate>{hint}</Text>}
    </Card>
);

export default Stat;
