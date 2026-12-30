import { useModelVersions } from "../hooks/useModelVersions";
import { longDay } from "../lib/format";
import { useReplay } from "../state/replay";
import { Await, Empty, Src } from "./ui";

// The versions of one model: their scores, the active one, and the buttons to train and to activate.
export function ModelVersions({
  name,
  metric,
  onActivated,
}: {
  name: string;
  metric: { key: string; label: string; unit: string; digits: number };
  onActivated: () => void;
}) {
  const { setGamePlan } = useReplay();
  const { versions, pending, error, train, activate } = useModelVersions(name, () => {
    setGamePlan(() => null); // the plans tried were scored with the old version
    onActivated();
  });
  const score = (scores: Record<string, number>) => scores[metric.key]?.toFixed(metric.digits) ?? "n/a";
  return (
    <section className="board versions fill" aria-labelledby="versions-h">
      <header>
        <h2 id="versions-h">Versions</h2>
        <span className="note">Each training is kept. The app uses the active one, and you can go back to an older one. Lower errors are better.</span>
        <div className="right">
          {pending === "train" && (
            <span className="note" role="status">
              Training can take a few minutes.
            </span>
          )}
          <button className="btn small primary" onClick={train} disabled={pending !== null}>
            {pending === "train" ? "Training" : "Train a new version"}
          </button>
        </div>
      </header>
      {error && (
        <div className="notice" role="alert" style={{ marginBottom: 10 }}>
          {error}
        </div>
      )}
      <Await r={versions} what="the versions" isEmpty={(d) => d.length === 0} empty={<Empty title="No versions yet" />}>
        {(list) => (
          <div className="scroll" tabIndex={0} role="region" aria-label="Model versions">
            <table className="table fold">
              <thead>
                <tr>
                  <th>Version</th>
                  <th>Trained</th>
                  <th className="r">
                    <Src k="metrics">Validation {metric.label} ({metric.unit})</Src>
                  </th>
                  <th className="r">
                    <Src k="metrics">Test {metric.label} ({metric.unit})</Src>
                  </th>
                  <th className="r">Active</th>
                </tr>
              </thead>
              <tbody>
                {list.map((v) => (
                  <tr key={v.version}>
                    <td className="num">{v.version}</td>
                    <td className="num dim" data-label="Trained">{longDay(v.created_at.slice(0, 10))}</td>
                    <td className="r num" data-label="Validation">{score(v.validation)}</td>
                    <td className="r num" data-label="Test">{score(v.test)}</td>
                    <td className="r" data-label="Active">
                      {v.active ? (
                        <span className="badge ok">Active</span>
                      ) : (
                        <button className="btn small" onClick={() => activate(v.version)} disabled={pending !== null} aria-label={`Activate version ${v.version}`}>
                          {pending === v.version ? "Activating" : "Activate"}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Await>
    </section>
  );
}
