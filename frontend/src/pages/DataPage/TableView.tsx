import { Alert, Group, Loader, Pagination, Progress, SegmentedControl, SimpleGrid, Stack, Table, Text, Tooltip } from "@mantine/core";
import type { Cell as CellValue, TableGroup } from "../../api/data";
import PageGrid from "../../components/layout/PageGrid/PageGrid";
import PanelCard from "../../components/PanelCard/PanelCard";
import Stat from "../../components/Stat/Stat";
import useTableView, { tableGroups } from "../../hooks/useTableView";

const Loading = ({ text }: { text: string }) => (
    <Group>
        <Loader size="sm" />
        <Text c="dimmed">{text}</Text>
    </Group>
);

const Cell = ({ value }: { value: CellValue }) => (value === null ? <Text c="dimmed">–</Text> : <>{value}</>);

// One table of a group: a summary of the selected table and its rows, 50 for each page.
type TableViewProps = { group: TableGroup; name: string; choose: (value: string) => void; page: number; setPage: (page: number) => void };

const TableView = ({ group, name, choose, page, setPage }: TableViewProps) => {
    const { pageCount, note, summary, summaryError, rows, rowsError, rowsLoading } = useTableView(group, name, page);
    const { label, options, loading } = tableGroups[group];

    return (
        <>
            <Group justify="space-between">
                <SegmentedControl aria-label={label} data={options} value={name} onChange={choose} />
                <Text size="sm" c="dimmed">{note}</Text>
            </Group>
            <PageGrid>
                <PanelCard title="Columns" description="Type and missing values of each column.">
                    {summaryError && <Alert color="red" title="Could not read the table">{summaryError}</Alert>}
                    {!summary && !summaryError && <Loading text={loading} />}
                    {summary && (
                        <Stack>
                            <SimpleGrid cols={2}>
                                <Stat label="Rows" value={summary.row_count.toLocaleString("en-US")} />
                                <Stat label="Columns" value={String(summary.columns.length)} />
                            </SimpleGrid>
                            <Table horizontalSpacing="xs" fz="xs">
                                <Table.Thead>
                                    <Table.Tr>
                                        <Table.Th>Name</Table.Th>
                                        <Table.Th>Type</Table.Th>
                                        <Table.Th>Missing</Table.Th>
                                    </Table.Tr>
                                </Table.Thead>
                                <Table.Tbody>
                                    {summary.columns.map((column) => (
                                        <Table.Tr key={column.name}>
                                            <Table.Td>{column.name}</Table.Td>
                                            <Table.Td c="dimmed">{column.dtype}</Table.Td>
                                            <Table.Td>
                                                <Tooltip label={`${column.missing_count.toLocaleString("en-US")} missing`}>
                                                    <Text size="xs">{(column.missing_share * 100).toFixed(1)}%</Text>
                                                </Tooltip>
                                                <Progress value={column.missing_share * 100} size="xs" />
                                            </Table.Td>
                                        </Table.Tr>
                                    ))}
                                </Table.Tbody>
                            </Table>
                        </Stack>
                    )}
                </PanelCard>
                <PanelCard
                    title="Rows"
                    description={rows && `${rows.total.toLocaleString("en-US")} rows`}
                    span={2}
                    footer={
                        rows && (
                            <Group>
                                <Pagination total={pageCount} value={page} onChange={setPage} />
                                {rowsLoading && <Loader size="sm" />}
                            </Group>
                        )
                    }
                >
                    {rowsError && <Alert color="red" title="Could not read the rows">{rowsError}</Alert>}
                    {!rows && !rowsError && <Loading text={loading} />}
                    {rows && (
                        <Table stickyHeader>
                            <Table.Thead>
                                <Table.Tr>
                                    {rows.columns.map((column) => (
                                        <Table.Th key={column} miw={100}>{column}</Table.Th>
                                    ))}
                                </Table.Tr>
                            </Table.Thead>
                            <Table.Tbody>
                                {rows.rows.map((row, index) => (
                                    <Table.Tr key={rows.offset + index}>
                                        {row.map((value, column) => (
                                            <Table.Td key={rows.columns[column]}><Cell value={value} /></Table.Td>
                                        ))}
                                    </Table.Tr>
                                ))}
                            </Table.Tbody>
                        </Table>
                    )}
                </PanelCard>
            </PageGrid>
        </>
    );
};

export default TableView;
