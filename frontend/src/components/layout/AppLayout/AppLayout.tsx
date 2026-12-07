import { Anchor, AppShell, Box, Breadcrumbs, Container, Group, Text } from "@mantine/core";
import { Link, Outlet } from "react-router";
import BackendStatus from "../../BackendStatus/BackendStatus";
import TeamSelect from "../../TeamSelect/TeamSelect";
import Footer from "../Footer/Footer";
import { getPage } from "../../../config/navigation";
import { useCurrentPage } from "../../../hooks/useCurrentPage";
import { useExtraCrumbLabel } from "../../../hooks/useExtraCrumb";
import classes from "./AppLayout.module.css";

// Shell with sticky translucent header (breadcrumbs as navigation) and the routed page.
const AppLayout = () => {
    const home = getPage("/");
    const page = useCurrentPage();
    const extra = useExtraCrumbLabel();
    const current = page?.key === home.key ? undefined : (page?.label ?? "Not found");

    return (
        <AppShell
            header={{ height: 56 }}
            classNames={{ header: classes.header }}
        >
            <AppShell.Header>
                <Container h="100%">
                    <Group h="100%" justify="space-between" wrap="nowrap">
                        <Box component="nav" aria-label="Breadcrumb" miw={0}>
                            <Breadcrumbs className={classes.breadcrumbs}>
                                <Anchor component={Link} to={home.path} fw={600} size="lg" c="white" aria-current={current ? undefined : "page"}>Playgorithm</Anchor>
                                {current && page && extra && <Anchor component={Link} to={page.path} c="white">{current}</Anchor>}
                                {current && !extra && <Text c="white" truncate aria-current="page">{current}</Text>}
                                {current && extra && <Text c="white" truncate aria-current="page">{extra}</Text>}
                            </Breadcrumbs>
                        </Box>
                        <Group gap="md" wrap="nowrap">
                            <TeamSelect />
                            <BackendStatus />
                        </Group>
                    </Group>
                </Container>
            </AppShell.Header>
            <AppShell.Main display="flex" className={classes.main}>
                <Container py="md" w="100%" className={classes.content}>
                    <Outlet />
                </Container>
                <Footer />
            </AppShell.Main>
        </AppShell>
    );
};

export default AppLayout;
