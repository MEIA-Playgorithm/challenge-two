import { Text } from "@mantine/core";
import { BLOCKS, BLOCKS_PER_QUARTER } from "../../hooks/season/rotation";
import classes from "./RotationTimeline.module.css";

export type TimelineRow = { id: number | string; name: string; minutes: number; starter: boolean; blocks: boolean[] };

const QUARTERS = ["Q1", "Q2", "Q3", "Q4"];

// The 48 minutes as 12 blocks of 4 minutes. A mint cell means the player is on court. Each block has 5 players.
const RotationTimeline = ({ rows }: { rows: TimelineRow[] }) => (
    <div>
        <div className={classes.row}>
            <span />
            <span />
            {QUARTERS.map((quarter) => (
                <Text key={quarter} size="xs" c="dimmed" className={classes.quarter}>{quarter}</Text>
            ))}
        </div>
        {rows.map((row) => (
            <div key={row.id} className={classes.row}>
                <Text size="xs" fw={row.starter ? 600 : 400} truncate>{row.name}</Text>
                <Text size="xs" c="dimmed" ta="right" pr={4}>{row.minutes}</Text>
                {row.blocks.slice(0, BLOCKS).map((on, block) => (
                    <div
                        key={block}
                        aria-label={`${row.name} block ${block + 1}: ${on ? (block > 0 && !row.blocks[block - 1] ? "enters" : "on court") : "bench"}`}
                        className={[classes.cell, on ? classes.on : "", on && block > 0 && !row.blocks[block - 1] ? classes.enters : "",block % BLOCKS_PER_QUARTER === 0 && block > 0 ? classes.quarterStart : ""].join(" ")}
                    />
                ))}
            </div>
        ))}
    </div>
);

export default RotationTimeline;
