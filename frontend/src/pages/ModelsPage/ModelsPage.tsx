import { Tabs } from "@mantine/core";
import PageLayout from "../../components/layout/PageLayout/PageLayout";
import ModelView from "./ModelView";
import classes from "./ModelsPage.module.css";

// One tab for each prediction.
const ModelsPage = () => (
    <PageLayout>
        <Tabs defaultValue="game-result" keepMounted={false} className={classes.tabs}>
            <Tabs.List>
                <Tabs.Tab value="game-result">Game result</Tabs.Tab>
                <Tabs.Tab value="player-stats">Player stats</Tabs.Tab>
                <Tabs.Tab value="availability">Availability</Tabs.Tab>
            </Tabs.List>
            <Tabs.Panel value="game-result" className={classes.panel}>
                <ModelView name="game_result" />
            </Tabs.Panel>
            <Tabs.Panel value="player-stats" className={classes.panel}>
                <ModelView name="player_performance" />
            </Tabs.Panel>
            <Tabs.Panel value="availability" className={classes.panel}>
                <ModelView name="availability" />
            </Tabs.Panel>
        </Tabs>
    </PageLayout>
);

export default ModelsPage;
