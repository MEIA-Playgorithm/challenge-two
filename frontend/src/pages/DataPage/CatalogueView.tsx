import { Accordion, Alert, Badge, Button, Group, Loader, SimpleGrid, Table, Text } from "@mantine/core";
import PageGrid from "../../components/layout/PageGrid/PageGrid";
import PanelCard from "../../components/PanelCard/PanelCard";
import Stat from "../../components/Stat/Stat";
import useCatalogue, { fileName, formatSize, isUsedInTraining } from "../../hooks/useCatalogue";

// Every dataset on disk. The files that training uses are marked and open in the Raw tab.
const CatalogueView = ({ onOpen }: { onOpen: (table: string) => void }) => {
    const { sources, loading, error, sourceCount, fileCount, totalSize, trainingSize } = useCatalogue();

    return (
        <>
            <SimpleGrid cols={{ base: 2, md: 4 }}>
                <Stat label="Sources" value={String(sourceCount)} />
                <Stat label="Files" value={String(fileCount)} />
                <Stat label="Total size" value={formatSize(totalSize)} />
                <Stat label="Used in training" value={formatSize(trainingSize)} />
            </SimpleGrid>
            <PageGrid>
                <PanelCard title="Sources" description="The files that training uses are marked." span={3}>
                    {error && <Alert color="red" title="Could not load the catalogue">{error}</Alert>}
                    {loading && <Loader size="sm" />}
                    <Accordion multiple defaultValue={sources.map((source) => source.name)}>
                        {sources.map((source) => (
                            <Accordion.Item key={source.name} value={source.name}>
                                <Accordion.Control>
                                    <Group justify="space-between" pr="md">
                                        <Group>
                                            <Text>{source.name}</Text>
                                            {isUsedInTraining(source) && <Badge>Used in training</Badge>}
                                        </Group>
                                        <Text size="sm" c="dimmed">{formatSize(source.size_bytes)}</Text>
                                    </Group>
                                </Accordion.Control>
                                <Accordion.Panel>
                                    <Table>
                                        <Table.Thead>
                                            <Table.Tr>
                                                <Table.Th>File</Table.Th>
                                                <Table.Th>Size</Table.Th>
                                                <Table.Th>Columns</Table.Th>
                                                <Table.Th />
                                            </Table.Tr>
                                        </Table.Thead>
                                        <Table.Tbody>
                                            {source.files.map((file) => (
                                                <Table.Tr key={file.path}>
                                                    <Table.Td>{fileName(file.path)}</Table.Td>
                                                    <Table.Td>{formatSize(file.size_bytes)}</Table.Td>
                                                    <Table.Td>{file.column_count}</Table.Td>
                                                    <Table.Td>
                                                        {file.table !== null && (
                                                            <Group gap="xs" wrap="nowrap">
                                                                <Badge>Used in training</Badge>
                                                                <Button size="xs" variant="light" onClick={() => onOpen(file.table ?? "")}>Open</Button>
                                                            </Group>
                                                        )}
                                                    </Table.Td>
                                                </Table.Tr>
                                            ))}
                                        </Table.Tbody>
                                    </Table>
                                </Accordion.Panel>
                            </Accordion.Item>
                        ))}
                    </Accordion>
                </PanelCard>
            </PageGrid>
        </>
    );
};

export default CatalogueView;
