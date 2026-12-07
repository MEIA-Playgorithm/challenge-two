import { Card, ScrollArea, Stack, Text, Title } from "@mantine/core";
import type { ReactNode } from "react";
import classes from "./PanelCard.module.css";

type PanelCardProps = {
    title: string;
    description?: string;
    // Number of grid columns the card covers on wide screens.
    span?: 2 | 3;
    // Content under the scrolling body, for example a pagination.
    footer?: ReactNode;
    children: ReactNode;
};

const spanClasses = { 2: classes.span2, 3: classes.span3 };

// A dashboard card with a title. Long content scrolls inside the card, not in the page.
const PanelCard = ({ title, description, span, footer, children }: PanelCardProps) => (
    <Card className={span ? `${classes.card} ${spanClasses[span]}` : classes.card}>
        <Stack gap={2} mb="sm">
            <Title order={4}>{title}</Title>
            {description && <Text size="sm" c="dimmed">{description}</Text>}
        </Stack>
        <ScrollArea className={classes.body}>{children}</ScrollArea>
        {footer && <Stack mt="sm">{footer}</Stack>}
    </Card>
);

export default PanelCard;
