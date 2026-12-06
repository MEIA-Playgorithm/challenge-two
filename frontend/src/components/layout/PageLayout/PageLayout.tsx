import { Group, Stack } from "@mantine/core";
import type { ReactNode } from "react";
import classes from "./PageLayout.module.css";

type PageLayoutProps = { actions?: ReactNode; children: ReactNode };

// Page content with optional controls on the right above the page cards.
const PageLayout = ({ actions, children }: PageLayoutProps) => (
    <Stack gap="md" className={classes.page}>
        {actions && <Group justify="flex-end">{actions}</Group>}
        {children}
    </Stack>
);

export default PageLayout;
