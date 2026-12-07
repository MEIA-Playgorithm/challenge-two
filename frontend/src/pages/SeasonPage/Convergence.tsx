import { Stack, Text } from "@mantine/core";
import classes from "./Convergence.module.css";

const WIDTH = 200;
const HEIGHT = 40;

// The best value of each generation of the genetic algorithm, as a small line.
const Convergence = ({ history }: { history: number[] }) => {
    if (history.length < 2) return null;
    const low = Math.min(...history);
    const range = Math.max(...history) - low || 1;
    const points = history.map((value, i) => `${(i / (history.length - 1)) * WIDTH},${HEIGHT - ((value - low) / range) * HEIGHT}`).join(" ");
    return (
        <Stack gap={2}>
            <svg className={classes.line} viewBox={`0 0 ${WIDTH} ${HEIGHT}`} preserveAspectRatio="none" role="img" aria-label="Convergence of the genetic algorithm">
                <polyline points={points} vectorEffect="non-scaling-stroke" />
            </svg>
            <Text size="xs" c="dimmed">Convergence: {history.length} generations, from {history[0].toFixed(1)} to {history[history.length - 1].toFixed(1)}.</Text>
        </Stack>
    );
};

export default Convergence;
