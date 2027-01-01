import type { ReactNode } from "react";
import { useLocation, useSearchParams } from "react-router-dom";
import { Bones } from "./Bones";
import { Segmented, Tabs } from "./ui";

// The frame of each page while its data loads: the same grid and the same cards as the page, with grey shapes inside.
// The answer then fills the cards, so nothing moves on the screen.

function Card({ title, className, children }: { title?: ReactNode; className?: string; children: ReactNode }) {
  return (
    <section className={`board framed ${className ?? ""}`}>
      {title !== undefined && (
        <header>
          <h2>{title}</h2>
        </header>
      )}
      {children}
    </section>
  );
}

// The headline of a page. A page with an action on the right keeps its place.
function Head({ title, action, logo, tall, duo }: { duo?: boolean; title?: string; action?: boolean | 2; logo?: boolean; tall?: number }) {
  return (
    <section className={duo ? "answer duo" : "answer"} style={tall ? { minHeight: tall } : undefined}>
      {logo && <span className="team-logo bone-logo" style={{ width: 48, height: 48 }} />}
      <div>
        <h1>{title ?? <span className="bone-line" />}</h1>
      </div>
      {action && (
        <div className="aside">
          <span className="btn bone-btn" />
          {action === 2 && <span className="btn bone-btn" style={{ minWidth: 176 }} />}
        </div>
      )}
    </section>
  );
}

export const PLAN_TABS = [
  ["matchup", "Matchup"],
  ["rotation", "Rotation"],
  ["strategy", "Strategy"],
  ["subs", "Substitutions"],
  ["closing", "Last quarter"],
  ["horizon", "Next games"],
] as const;
export type PlanTab = (typeof PLAN_TABS)[number][0];

export function PlanTabFrame({ tab }: { tab: PlanTab }) {
  if (tab === "matchup")
    return (
      <div className="hub-matchup">
        <Card title="Why we win or lose">
          <Bones kind="bars" n={10} />
        </Card>
        <Card title="Who makes the difference">
          <Bones kind="text" n={4} />
          <Bones kind="faces" n={4} />
          <Bones kind="faces" n={4} />
        </Card>
      </div>
    );
  if (tab === "rotation")
    return (
      <Card className="rotation" title="Press a player to change him">
        <div className="on-court">
          <Bones kind="court" n={1} />
          <Bones kind="tiles" n={10} />
        </div>
      </Card>
    );
  if (tab === "strategy")
    return (
      <div className="hub-strategy">
        <Card title="What matters tonight?">
          <Bones kind="bars" n={9} />
        </Card>
        <Card title="Plans">
          <Bones n={6} />
        </Card>
      </div>
    );
  if (tab === "subs")
    return (
      <div className="hub-subs">
        <Card>
          <Bones kind="court" n={1} />
        </Card>
        <Card title="Substitutions">
          <Bones n={10} />
        </Card>
      </div>
    );
  if (tab === "closing")
    return (
      <div className="hub-closing">
        <Card title="When can the starters rest?">
          <Bones kind="chart" n={1} />
        </Card>
        <Card className="closing-advice">
          <Bones kind="text" n={9} />
        </Card>
      </div>
    );
  return (
    <div className="hub-horizon">
      <Card>
        <Bones n={8} />
      </Card>
    </div>
  );
}

function PlanFrame() {
  const [params, setParams] = useSearchParams();
  const tab = PLAN_TABS.find(([t]) => t === params.get("tab"))?.[0] ?? "matchup";
  return (
    <>
      <Head action duo />
      <div className="hub fill">
        <div className="hub-main">
          <Tabs id="hub" label="Game plan" value={tab} onChange={(t) => setParams({ tab: t }, { replace: true })} tabs={PLAN_TABS} />
          <div role="tabpanel" id="hub-panel" aria-labelledby={`hub-tab-${tab}`}>
            {tab === "strategy" ? (
              <div className="strategy-tab">
                <Segmented
                  label="Choose by"
                  value="goals"
                  onChange={() => undefined}
                  options={[
                    { value: "goals", label: "What matters tonight" },
                    { value: "stats", label: "Style of play" },
                  ]}
                />
                <PlanTabFrame tab={tab} />
              </div>
            ) : (
              <PlanTabFrame tab={tab} />
            )}
          </div>
        </div>
      </div>
    </>
  );
}

export const TipOffFrame = () => (
  <>
    <Bones kind="ring" />
    <div className="margin-curve bones-curve" aria-hidden="true" />
  </>
);

function HomeFrame() {
  return (
    <>
      <div className="bento">
        <section className="board hero framed">
          <div className="hero-side">
            <span className="bone-logo" />
            <h2>&nbsp;</h2>
            <p>&nbsp;</p>
          </div>
          <div className="hero-mid">
            <h1>&nbsp;</h1>
            <p>&nbsp;</p>
            <TipOffFrame />
            <span className="btn primary big bone-btn">&nbsp;</span>
          </div>
          <div className="hero-side">
            <span className="bone-logo" />
            <h2>&nbsp;</h2>
            <p>&nbsp;</p>
          </div>
        </section>
        <section className="board framed decide-card">
          <header>
            <h2>What decides it</h2>
          </header>
          <WhyFrame />
        </section>
        <section className="board framed out-card">
          <header>
            <h2>Out or in doubt</h2>
          </header>
          <OutFrame />
          <OutFrame />
        </section>
      </div>
      <section className="board fill replay framed">
        <header>
          <h2>Season</h2>
        </header>
        <Bones kind="chart" n={1} />
      </section>
      <p className="office-status faint">Checking the systems.</p>
    </>
  );
}

export const WhyFrame = () => (
  <ul className="decides" aria-hidden="true">
    {[0, 1].map((n) => (
      <li key={n}>
        <span className="bone-line" />
      </li>
    ))}
  </ul>
);
export const OutFrame = ({ name }: { name?: string }) => (
  <div className="out-row">
    <h3>{name ?? "\u00a0"}</h3>
    <Bones kind="faces" n={4} />
  </div>
);

export const TrustCards = ({ n }: { n: number }) => (
  <>
    {Array.from({ length: n }, (_, i) => (
      <Card key={i} className="trust-card">
        <Bones kind="text" n={9} />
      </Card>
    ))}
  </>
);

// Cards side by side, as on most pages of Trust.
export const Cards = ({ className = "settings-grid", n = 2 }: { className?: string; n?: number }) => (
  <div className={`${className} fill`}>
    {Array.from({ length: n }, (_, i) => (
      <Card key={i}>
        <Bones n={9} />
      </Card>
    ))}
  </div>
);

// 1 wide card, with or without tabs above it.
export const TabsAndCard = () => (
  <>
    <span className="tabs bone-tabs" />
    <Card className="fill">
      <Bones n={9} />
    </Card>
  </>
);

// tall: the height of a headline of 2 lines, or more, in pixels.
export const HeadAndCards = ({ action = true, tall, ...cards }: { action?: boolean; tall?: number; className?: string; n?: number }) => (
  <>
    <Head action={action} tall={tall} />
    <Cards {...cards} />
  </>
);

export const BackFrame = () => <Cards className="back-grid" />;

export const PlayerFrame = () => (
  <>
    <div className="player-top">
      <section className="answer player-hero">
        <span className="bone-logo small" />
        <div className="hero-text">
          <h1>
            <span className="bone-line" />
          </h1>
        </div>
      </section>
      <Card className="player-line">
        <Bones kind="text" n={3} />
      </Card>
    </div>
    <div className="office-views">
      <span className="seg bone-seg" style={{ height: 27 }} />
    </div>
    <Cards className="player-view" />
  </>
);

export const SheetFrame = () => (
  <>
    <Head title="Game sheet" action={2} />
    <article className="sheet framed" aria-label="Game sheet">
      <Bones kind="text" n={18} />
    </article>
  </>
);

// The frame of the open page, for the time before the season of the team is here.
export function PageFrame() {
  const { pathname } = useLocation();
  if (pathname === "/") return <HomeFrame />;
  if (pathname === "/plan") return <PlanFrame />;
  if (pathname === "/sheet") return <SheetFrame />;
  if (pathname === "/predict")
    return (
      <>
        <Head action />
        <div className="predict-grid fill">
          <Card title="Who wins, and why">
            <PredictFrame />
          </Card>
          <Card title="Each player">
            <Bones n={12} />
          </Card>
        </div>
      </>
    );
  if (pathname === "/trades")
    return (
      <>
        <Head />
        <div className="office-trade-bar">
          <span className="seg bone-seg" />
        </div>
        <div className="trades-grid trades-all fill">
          <Card title="Who must stay?">
            <Bones n={12} />
          </Card>
          <Card title="Who to call">
            <Bones kind="chart" n={1} />
          </Card>
        </div>
      </>
    );
  if (pathname.startsWith("/season/game/"))
    return (
      <>
        <Head action logo />
        <BackFrame />
      </>
    );
  if (pathname.startsWith("/season/player/")) 
    return (
      <>
        <p className="crumbs" style={{ minHeight: 30 }} />
        <PlayerFrame />
      </>
    );
  if (pathname === "/season")
    return (
      <>
        <Head action />
        <Card className="fill">
          <span className="tabs bone-tabs" />
          <Bones n={10} />
        </Card>
      </>
    );
  return <HeadAndCards />;
}

export const PredictFrame = () => (
  <>
    <Bones kind="gauge" />
    <Bones kind="bars" n={9} />
  </>
);
