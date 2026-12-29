import type { GameRead } from "../api";
import { WinBar } from "../components/charts";
import { Src } from "../components/ui";
import { pct, signed } from "../lib/format";
import { useReplay, type TriedPlan } from "../state/replay";

type Props = {
  tried: TriedPlan[];
  current: number;
  dirty: boolean;
  busy: boolean;
  error: string | null;
  refresh: () => void;
  load: (i: number) => void;
  read: GameRead;
  oppId: string;
  oppCity: string;
};

// The game plan card of the hub: the win chance of the plan shown, the refresh button and every plan tried.
export function PlanSide({ tried, current, dirty, busy, error, refresh, load, read, oppId, oppCity }: Props) {
  const { team } = useReplay();
  const shown = tried[current] ?? tried[0]!;
  const model = tried[0]!;
  const win = shown.score.win_probability;
  const order = [...tried.keys()].sort((a, b) => Number(tried[b]!.own) - Number(tried[a]!.own) || (tried[a]!.own ? b - a : a - b));
  return (
    <aside className="board hub-side" aria-labelledby="gp-h">
      <header>
        <h2 id="gp-h">Game plan</h2>
      </header>
      {win === null ? (
        <p className="dim">No win chance: this plan has no lineup.</p>
      ) : (
        <WinBar p={win} us={team.city} them={oppCity} src="winPlan" usId={team.id} themId={oppId} />
      )}
      <p className="faint" style={{ fontSize: 13, margin: "6px 0 8px" }}>
        Win model{" "}
        <Src k="win">
          <span className="num">{pct(read.win.win_probability)}</span>
        </Src>
        , your plan adds{" "}
        <Src k="winPlan" extra={`Production weight: 1 unit of production is worth ${read.production_weight.toFixed(2)} points of margin.`}>
          <span className="num">{signed(shown.score.margin_change)}</span>
        </Src>{" "}
        points to the predicted margin.
      </p>
      {dirty && (
        <div className="notice" role="status" style={{ marginBottom: 10 }}>
          You changed the plan. Refresh to see its win chance.
        </div>
      )}
      {error && (
        <div className="notice" role="alert" style={{ marginBottom: 10 }}>
          {error}
        </div>
      )}
      <button className={`btn ${dirty ? "primary float" : ""}`} style={{ width: "100%" }} onClick={dirty ? refresh : undefined} aria-disabled={!dirty || busy} disabled={busy} title={!dirty ? "Change the plan first" : undefined}>
        {busy ? "Planning" : "Refresh win %"}
      </button>
      {!dirty && !busy && <p className="faint" style={{ fontSize: 12, marginTop: 4 }}>Change the plan to try another.</p>}
      <h3 className="dim" style={{ fontSize: 13, margin: "8px 0 4px" }}>
        Plans tried
      </h3>
      <p className="faint" style={{ fontSize: 12, marginBottom: 6 }}>
        A plan has the best plan score, not the best win chance: the score also keeps each player near his usual minutes.
      </p>
      <ul className="tried">
        {order.map((i) => {
          const t = tried[i]!;
          const same = !t.own && i > 0 && t.score.win_probability === model.score.win_probability && JSON.stringify(t.score.result.plan?.minutes) === JSON.stringify(model.score.result.plan?.minutes);
          return (
            <li key={i}>
              <button aria-pressed={i === current} onClick={() => load(i)}>
                <span>{t.label}</span>
                <b className="num">{t.score.win_probability === null ? "-" : pct(t.score.win_probability, 1)}</b>
                <span className="sub">
                  {t.score.result.plan ? `${t.score.result.plan.minutes.length} players, ${same ? "same plan as the model plan" : t.summary}` : (t.score.result.lock_error ?? "No plan")}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </aside>
  );
}
