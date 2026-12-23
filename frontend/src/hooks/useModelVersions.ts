import { useState } from "react";
import { getModelVersions, postActivateVersion, postTrainVersion } from "../api";
import { useResource } from "./useResource";

// The versions of one model, with the 2 actions on them. onActivated reloads what reads the active version.
export function useModelVersions(name: string, onActivated: () => void) {
  const versions = useResource(() => getModelVersions(name), [name]);
  const [pending, setPending] = useState<"train" | number | null>(null); // the action that runs: training or a version
  const [error, setError] = useState<string | null>(null);

  const run = async (action: "train" | number, call: () => Promise<unknown>) => {
    setPending(action);
    setError(null);
    try {
      await call();
      versions.retry();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setPending(null);
    }
  };

  return {
    versions,
    pending,
    error,
    train: () => run("train", () => postTrainVersion(name)),
    activate: (version: number) =>
      run(version, async () => {
        await postActivateVersion(name, version);
        onActivated();
      }),
  };
}
