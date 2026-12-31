import { getPlayModel, type WinModelVersion } from "../api";
import { useResource } from "../hooks/useResource";
import { pct, season } from "../lib/format";
import { PLAYS_FROM } from "../lib/squad";
import { WinBoards } from "../views/ModelWin";
import { TabsAndCard } from "./Frame";
import { Await, Src } from "./ui";

const WORDS = {
  right: "Right about him",
  calibration: "Is a 70% really 70%?",
  x: "chance to play it said",
  y: "how often he played",
  roc: "Does it tell who plays from who does not?",
  importance: "What it needs most",
};

// Who plays: a model on the injury report and the last games of a player. Page: Trust (Players, Who will play?).
export function AvailabilityRule() {
  const model = useResource(getPlayModel, []);
  return (
    <>
      <section className="answer">
        <div>
          <Answer model={model.data} />
          <p className="sub">
            Out on the injury report: he does not play. For every other player the app gives a chance, and the plan counts on him from {pct(PLAYS_FROM)}. When you know better, choose Can play or Out in the plan: your choice always wins.
          </p>
        </div>
      </section>
      <Await r={model} what="who will play" frame={<TabsAndCard />}>
        {(m) => <WinBoards model={m} words={WORDS} />}
      </Await>
    </>
  );
}

function Answer({ model }: { model: WinModelVersion | null }) {
  const e = model?.evidence[0]?.classification;
  const chosen = e?.candidates.find((c) => c.name === e.selected);
  const report = e?.baselines.test.status_table;
  if (!model || !chosen || !report) return <h1>Who will play?</h1>;
  return (
    <h1>
      Who will play? The app is right for{" "}
      <Src k="metrics">
        <b>{pct(chosen.test.accuracy, 1)}</b>
      </Src>{" "}
      of the players in {season(model.test_season)}. The injury report alone: {pct(report.accuracy, 1)}.
    </h1>
  );
}
