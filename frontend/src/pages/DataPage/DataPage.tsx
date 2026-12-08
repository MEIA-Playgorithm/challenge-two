import { Tabs } from "@mantine/core";
import PageLayout from "../../components/layout/PageLayout/PageLayout";
import useDataPage, { dataTabs } from "../../hooks/useDataPage";
import CatalogueView from "./CatalogueView";
import classes from "./DataPage.module.css";
import TableView from "./TableView";

// Browse the datasets: catalogue, raw files, processed tables and model features.
const DataPage = () => {
    const data = useDataPage();

    return (
        <PageLayout>
            <Tabs value={data.tab} onChange={data.chooseTab} keepMounted={false} className={classes.tabs}>
                <Tabs.List>
                    {dataTabs.map((tab) => (
                        <Tabs.Tab key={tab.value} value={tab.value}>{tab.label}</Tabs.Tab>
                    ))}
                </Tabs.List>
                <Tabs.Panel value="catalogue" className={classes.panel}>
                    <CatalogueView onOpen={data.openTable} />
                </Tabs.Panel>
                <Tabs.Panel value="raw" className={classes.panel}>
                    <TableView
                        group="raw"
                        name={data.selection.raw.name}
                        choose={(value) => data.chooseTable("raw", value)}
                        page={data.selection.raw.page}
                        setPage={(page) => data.setPage("raw", page)}
                    />
                </Tabs.Panel>
                <Tabs.Panel value="processed" className={classes.panel}>
                    <TableView
                        group="processed"
                        name={data.selection.processed.name}
                        choose={(value) => data.chooseTable("processed", value)}
                        page={data.selection.processed.page}
                        setPage={(page) => data.setPage("processed", page)}
                    />
                </Tabs.Panel>
                <Tabs.Panel value="features" className={classes.panel}>
                    <TableView
                        group="features"
                        name={data.selection.features.name}
                        choose={(value) => data.chooseTable("features", value)}
                        page={data.selection.features.page}
                        setPage={(page) => data.setPage("features", page)}
                    />
                </Tabs.Panel>
            </Tabs>
        </PageLayout>
    );
};

export default DataPage;
