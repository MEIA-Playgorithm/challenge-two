import { useState } from "react";
import type { Lock } from "../api/planning";

// The choices of the coach for the next game. They live in the page, so they stay when the view changes.
const useNextGameState = () => {
    const [step, setStep] = useState(0);
    const [locks, setLocks] = useState<Record<string, Lock>>({});

    // Lock a player as out or as a starter. Undefined removes the lock.
    const setLock = (playerId: string, lock: Lock | undefined) =>
        setLocks((current) => {
            const { [playerId]: _removed, ...rest } = current;
            return lock ? { ...rest, [playerId]: lock } : rest;
        });

    return { step, setStep, locks, setLock };
};

export type NextGameState = ReturnType<typeof useNextGameState>;

export default useNextGameState;
