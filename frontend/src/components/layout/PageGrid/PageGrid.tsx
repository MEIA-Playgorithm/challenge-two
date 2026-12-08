import { SimpleGrid } from "@mantine/core";
import type { ReactNode } from "react";
import classes from "./PageGrid.module.css";

// Three-column card grid that fills the height left in the page on wide screens.
const PageGrid = ({ children }: { children: ReactNode }) => (
    <SimpleGrid cols={{ base: 1, md: 3 }} className={classes.grid}>{children}</SimpleGrid>
);

export default PageGrid;
