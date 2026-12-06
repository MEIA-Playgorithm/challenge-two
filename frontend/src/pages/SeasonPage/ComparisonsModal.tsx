import { Group, Modal, Slider, Stack, Text } from "@mantine/core";
import type { Criterion } from "../../api/planning";

// The Saaty scale as a slider. 0 is equal. 1 to 8 means A is 2 to 9 times more important. -1 to -8 means B is.
const toSlider = (value: number) => (value >= 1 ? Math.round(value - 1) : -Math.round(1 / value - 1));
const toValue = (step: number) => (step >= 0 ? step + 1 : 1 / (1 - step));

const describe = (step: number, a: string, b: string) => {
    if (step === 0) return "Equal";
    const times = Math.abs(step) + 1;
    return `${step > 0 ? a : b} ${times === 9 ? "much more" : `${times}x more`} important`;
};

type Props = {
    opened: boolean;
    onClose: () => void;
    criteria: Criterion[];
    comparisons: number[][];
    onChange: (i: number, j: number, value: number) => void;
};

// One slider for each pair of criteria. The matrix stays reciprocal in the hook.
const ComparisonsModal = ({ opened, onClose, criteria, comparisons, onChange }: Props) => (
    <Modal opened={opened} onClose={onClose} title="Compare the criteria in pairs" size="lg">
        <Stack gap="sm">
            <Text size="sm" c="dimmed">Move the slider to the side of the criterion that matters more. The middle means equal.</Text>
            {criteria.flatMap((a, i) =>
                criteria.slice(i + 1).map((b, k) => {
                    const j = i + 1 + k;
                    const step = toSlider(comparisons[i][j]);
                    return (
                        <Stack key={`${a.key}-${b.key}`} gap={2}>
                            <Group justify="space-between" wrap="nowrap">
                                <Text size="sm" fw={step > 0 ? 600 : 400}>{a.label}</Text>
                                <Text size="xs" c="dimmed">{describe(step, a.label, b.label)}</Text>
                                <Text size="sm" fw={step < 0 ? 600 : 400}>{b.label}</Text>
                            </Group>
                            <Slider
                                aria-label={`${a.label} against ${b.label}`}
                                value={-step}
                                onChange={(value) => onChange(i, j, toValue(-value))}
                                min={-8}
                                max={8}
                                step={1}
                                label={null}
                                marks={[{ value: 0 }]}
                            />
                        </Stack>
                    );
                }),
            )}
        </Stack>
    </Modal>
);

export default ComparisonsModal;
