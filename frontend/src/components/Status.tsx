import { getHealth, type Health } from "../api";
import { useResource, type Resource } from "../hooks/useResource";
import { MODEL_LABEL } from "../lib/models";

const parts = (h: Health): { name: string; ok: boolean; breaks: string }[] => [
  { name: "Predictions", ok: h.services?.ml ?? false, breaks: "win chances and player predictions" },
  { name: "Plans", ok: h.services?.decisions ?? false, breaks: "game plans, substitutions and trades" },
  { name: "Data", ok: h.services?.database ?? false, breaks: "every page" },
  ...Object.entries(h.models ?? {}).map(([name, ok]) => ({ name: `Model: ${MODEL_LABEL[name] ?? name}`, ok, breaks: "the pages that use this model" })),
];

// The parts of the app and if they answer. A coach only needs it when something is wrong (onlyBroken), so Home stays
// quiet when all works. The Data page always shows it.
export function Status({ onlyBroken = false }: { onlyBroken?: boolean }) {
  const health: Resource<Health> = useResource(getHealth, []);
  if (health.status === "error")
    return (
      <p className="notice" role="alert">
        The app cannot reach its server, so no page can load new data.
        <button className="btn small" onClick={health.retry}>
          Try again
        </button>
      </p>
    );
  if (!health.data) return onlyBroken ? null : <p className="office-status faint">Checking the systems.</p>;
  const all = parts(health.data);
  const broken = all.filter((x) => !x.ok);
  if (onlyBroken && !broken.length) return null;
  return (
    <details className="office-status" open={broken.length > 0}>
      <summary>
        <span className={`badge ${broken.length ? "bad" : "ok"}`}>{broken.length ? "Something is not working" : "All systems ready"}</span>
      </summary>
      <ul>
        {all.map((x) => (
          <li key={x.name}>
            {x.name} <span className={x.ok ? "mint" : "red"}>{x.ok ? "ready" : `not ready: this affects ${x.breaks}`}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}
