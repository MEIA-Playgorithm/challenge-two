import { Alert, Collapse, Group, Loader, Table, Text, UnstyledButton } from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import type { ModelMetrics, TrainedModel } from "../../api/models";
import PageGrid from "../../components/layout/PageGrid/PageGrid";
import PanelCard from "../../components/PanelCard/PanelCard";
import useTrainedModels, { seasonLabel, techniqueLabel } from "../../hooks/useTrainedModels";

const note = "Trained by the ML service. Run python src/train.py in backend/ to train again.";

type MetricRow = { label: string; key: string; digits: number };

// The rows of the metric table: one for each score, or for each target.
const metricRows = (model: TrainedModel): MetricRow[] => {
    if (model.task === "classification") {
        return [
            { label: "Accuracy", key: "accuracy", digits: 3 },
            { label: "Log loss", key: "log_loss", digits: 3 },
            { label: "Brier score", key: "brier_score", digits: 3 },
            { label: "ROC AUC", key: "roc_auc", digits: 3 },
        ];
    }
    const targets = model.target.flatMap((target) => [
        { label: `${target} MAE`, key: `mae_${target}`, digits: 2 },
        { label: `${target} RMSE`, key: `rmse_${target}`, digits: 2 },
        { label: `${target} R²`, key: `r2_${target}`, digits: 3 },
    ]);
    return [{ label: "Mean MAE", key: "mean_mae", digits: 2 }, ...targets];
};

const value = (metrics: ModelMetrics, row: MetricRow) => (metrics[row.key] === undefined ? "-" : metrics[row.key].toFixed(row.digits));

const Features = ({ features }: { features: string[] }) => {
    const [opened, { toggle }] = useDisclosure(false);
    return (
        <>
            <UnstyledButton onClick={toggle}>
                <Text size="sm" c="dimmed">{features.length} features ({opened ? "hide" : "show"})</Text>
            </UnstyledButton>
            <Collapse expanded={opened}>
                <Text size="sm" c="dimmed">{features.join(", ")}</Text>
            </Collapse>
        </>
    );
};

// One trained model: the technique, the target, the data and the scores.
const ModelView = ({ name }: { name: string }) => {
    const { models, loading, error } = useTrainedModels();
    const model = models.find((item) => item.name === name);

    if (error) return <Alert color="red" title="Could not load the models">{error}</Alert>;
    if (loading) return <Loader size="sm" />;
    if (!model) return <Text c="dimmed">{note}</Text>;

    const { split, rows } = model;
    return (
        <PageGrid>
            <PanelCard title={techniqueLabel(model.technique)} description={note} span={2}>
                <Group gap="xl" mb="md" align="flex-start">
                    <Text size="sm">Target: {model.target.join(", ")}</Text>
                    <Text size="sm">Train: {rows.train} rows (before {seasonLabel(split.validation)})</Text>
                    <Text size="sm">Validation: {rows.validation} rows ({seasonLabel(split.validation)})</Text>
                    <Text size="sm">Test: {rows.test} rows ({seasonLabel(split.test)})</Text>
                </Group>
                <Features features={model.features} />
                <Table mt="md" miw={400}>
                    <Table.Thead>
                        <Table.Tr>
                            <Table.Th>Metric</Table.Th>
                            <Table.Th>Validation</Table.Th>
                            <Table.Th>Test</Table.Th>
                        </Table.Tr>
                    </Table.Thead>
                    <Table.Tbody>
                        {metricRows(model).map((row) => (
                            <Table.Tr key={row.key}>
                                <Table.Td>{row.label}</Table.Td>
                                <Table.Td>{value(model.validation, row)}</Table.Td>
                                <Table.Td>{value(model.test, row)}</Table.Td>
                            </Table.Tr>
                        ))}
                    </Table.Tbody>
                </Table>
            </PanelCard>
        </PageGrid>
    );
};

export default ModelView;
