import { useState } from "react";
import type { Lock } from "../api/planning";

// The choices of the coach for the next game. They live in the page, so they stay when the view changes.
const useNextGameState = () => {
    const [step, setStep] = useState(0);
    const [locks, setLocks] = useState<Record<string, Lock>>({});
    // The name of the profile of the coach (an AHP preset). Undefined uses the first preset.
    const [preset, setPreset] = useState<string>();

    // Lock a player as out or as a starter. Undefined removes the lock.
    const setLock = (playerId: string, lock: Lock | undefined) =>
        setLocks((current) => {
            const { [playerId]: _removed, ...rest } = current;
            return lock ? { ...rest, [playerId]: lock } : rest;
        });

    return { step, setStep, locks, setLock, preset, setPreset };
};

export type NextGameState = ReturnType<typeof useNextGameState>;

export default useNextGameState;
