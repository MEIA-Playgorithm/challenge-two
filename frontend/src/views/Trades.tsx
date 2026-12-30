import { useState } from "react";
import { Link } from "react-router-dom";
import { getTradePlayers, postTrade, postTradeSearch, type FoundTrade, type GamePlayers, type PlanResult, type SeasonGame, type TradeRequest, type TradeResult, type TradeSearchRequest, type TradeSide } from "../api";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { Await, Empty, Src } from "../components/ui";
import { useResource, type Resource } from "../hooks/useResource";
import { day, gameCount, lastName, signed } from "../lib/format";
import { useReplay } from "../state/replay";

const VERDICT: Record<TradeResult["verdict"], { title: string; tone: string }> = {
  both_gain: { title: "Both teams gain", tone: "ok" },
  only_you: { title: "Only you gain. They would refuse", tone: "warn" },
  no_gain: { title: "You gain nothing", tone: "warn" },
  you_lose: { title: "You lose", tone: "bad" },
  no_plan: { title: "Not possible", tone: "bad" },
};

export function TradesView() {
  const { nextGame } = useReplay();
  if (!nextGame) {
    return (
      <div className="page">
        <Empty title="No game left for a trade" action={<Link className="btn" to="/">Move the replay point</Link>}>
          The replay point is after the last game of the season.
        </Empty>
      </div>
    );
  }
  return <Trades key={nextGame.game_id} game={nextGame} />; // the key clears the picks when the game changes
}

function Trades({ game }: { game: SeasonGame }) {
  const { team, teams } = useReplay();
  const [partnerId, setPartnerId] = useState(game.opponent_id);
  const partners = Object.entries(teams)
    .filter(([id]) => id !== team.id)
    .sort(([, a], [, b]) => a.city.localeCompare(b.city) || a.name.localeCompare(b.name));
  return (
    <div className="page">
      <section className="answer">
        <div>
          <h1>Which trade would both teams accept?</h1>
          <p className="sub">
            Known before {day(game.date)}. It leaves out salaries, contracts, the trade deadline, defence beyond the box score and team chemistry. Real trades of 6 seasons did not prove these estimates, so use them to start a talk, not to end it.
          </p>
        </div>
        <label className="aside">
          <span className="dim">Trade with</span>
          <select className="select" value={partnerId} onChange={(e) => setPartnerId(e.target.value)}>
            {partners.map(([id, t]) => (
              <option key={id} value={id}>
                {t.city} {t.name}
              </option>
            ))}
          </select>
        </label>
      </section>
      <Desk key={partnerId} game={game} partnerId={partnerId} />
    </div>
  );
}

type Question = { kind: "judge"; body: TradeRequest } | { kind: "find"; body: TradeSearchRequest };

const toggled = (list: string[], id: string) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);

// The 2 rosters and the answer, for 1 partner team.
function Desk({ game, partnerId }: { game: SeasonGame; partnerId: string }) {
  const { team, opponent } = useReplay();
  const partner = opponent(partnerId);
  const ours = useResource(() => getTradePlayers(team.id, game.game_id, team.id), [team.id]);
  const theirs = useResource(() => getTradePlayers(team.id, game.game_id, partnerId), [team.id]);
  const [send, setSend] = useState<string[]>([]);
  const [receive, setReceive] = useState<string[]>([]);
  const [keep, setKeep] = useState<string[]>([]);
  const [question, setQuestion] = useState<Question | null>(null); // the question on screen; a new pick clears it
  const names = new Map([...(ours.data?.players ?? []), ...(theirs.data?.players ?? [])].map((p) => [p.player_id, p.name]));
  const change = (update: () => void) => {
    update();
    setQuestion(null);
  };

  return (
    <div className="trades-grid fill">
      <section className="board" aria-labelledby="send-h">
        <header>
          <h2 id="send-h" className="with-media">
            <TeamLogo id={team.id} size={26} /> Send from the {team.name}
          </h2>
        </header>
        <Picks
          r={ours}
          what={`${team.name} players`}
          legend="Players to send"
          picked={send}
          onToggle={(id) => change(() => (setSend((l) => toggled(l, id)), setKeep((l) => l.filter((x) => x !== id))))}
          kept={keep}
          onKeep={(id) => change(() => (setKeep((l) => toggled(l, id)), setSend((l) => l.filter((x) => x !== id))))}
        />
      </section>
      <section className="board" aria-labelledby="get-h">
        <header>
          <h2 id="get-h" className="with-media">
            <TeamLogo id={partnerId} size={26} /> Receive from the {partner.name}
          </h2>
        </header>
        <Picks r={theirs} what={`${partner.name} players`} legend="Players to receive" picked={receive} onToggle={(id) => change(() => setReceive((l) => toggled(l, id)))} />
      </section>

      <section className="board" aria-labelledby="res-h">
        <h2 id="res-h" className="sr-only">The answer</h2>
        <div className="trade-actions">
          <button
            className="btn primary"
            disabled={receive.length > 2}
            onClick={() => setQuestion({ kind: "find", body: { partner_id: partnerId, untouchable: keep, wanted: receive } })}
          >
            Find a trade both accept
          </button>
          <button className="btn" disabled={!send.length && !receive.length} onClick={() => setQuestion({ kind: "judge", body: { partner_id: partnerId, send, receive } })}>
            Judge my picks
          </button>
        </div>
        <div className="scroll">
          {!question ? (
            <Empty title="Ask for a trade">
              The search tries every swap of 1 or 2 players. It never sends a player you mark Keep, and a player you tick on their side must be in the trade. To test your own idea, tick players on both sides and judge it.
            </Empty>
          ) : question.kind === "judge" ? (
            <Judged key={JSON.stringify(question.body)} gameId={game.game_id} body={question.body} names={names} />
          ) : (
            <Found key={JSON.stringify(question.body)} gameId={game.game_id} body={question.body} names={names} />
          )}
        </div>
      </section>
    </div>
  );
}

function Judged({ gameId, body, names }: { gameId: string; body: TradeRequest; names: Map<string, string> }) {
  const { team } = useReplay();
  const r = useResource(() => postTrade(team.id, gameId, body), []);
  return (
    <Await r={r} what="the plans of both teams" slowNote="Each team plans its minutes again.">
      {(result) => <Verdict send={body.send} receive={body.receive} result={result} names={names} />}
    </Await>
  );
}

function Found({ gameId, body, names }: { gameId: string; body: TradeSearchRequest; names: Map<string, string> }) {
  const { team, opponent } = useReplay();
  const r = useResource(() => postTradeSearch(team.id, gameId, body), []);
  const [at, setAt] = useState(0);
  return (
    <Await r={r} what="the trades" slowNote="The planner checks the best swaps for both teams.">
      {(d) => {
        const trade = d.trades[at];
        const counts = `${d.swaps.toLocaleString("en-US")} swaps tried, ${d.promising} passed the quick check for both teams, and the planner judged the best ${d.checked}.`;
        if (!trade) {
          return (
            <Empty title={`No trade found that helps both the ${team.name} and the ${opponent(body.partner_id).name}`}>
              {counts} None gave each team {d.min_gain} points or more in an average game. Try another team.
            </Empty>
          );
        }
        return (
          <>
            <p className="dim">{counts}</p>
            <ol className="trade-list">
              {d.trades.map((t, i) => (
                <li key={`${t.send.join()}-${t.receive.join()}`}>
                  <button className="trade-option" aria-pressed={i === at} onClick={() => setAt(i)}>
                    <b>{i + 1}.</b> {players(t.send, names)} for {players(t.receive, names)}
                  </button>
                </li>
              ))}
            </ol>
            <Verdict send={trade.send} receive={trade.receive} result={trade.result} names={names} />
          </>
        );
      }}
    </Await>
  );
}

const players = (ids: FoundTrade["send"], names: Map<string, string>) => ids.map((id) => names.get(id) ?? id).join(" and ") || "nobody";

function Verdict({ send, receive, result, names }: { send: string[]; receive: string[]; result: TradeResult; names: Map<string, string> }) {
  const { team, opponent } = useReplay();
  const { title, tone } = VERDICT[result.verdict];
  const sides = [
    { side: result.ours, name: team.name, incoming: receive },
    { side: result.theirs, name: opponent(result.theirs.team_id).name, incoming: send },
  ];
  return (
    <>
      <h3 className="trade-verdict">
        <span className={`badge ${tone}`}>{title}</span>
      </h3>
      <p>
        You send {players(send, names)} and receive {players(receive, names)}.
      </p>
      <div className="grid-2">
        {sides.map(({ side, name }) => (
          <SideCard key={side.team_id} side={side} name={name} minGain={result.min_gain} />
        ))}
      </div>
      <details className="trade-plans">
        <summary>Minutes before and after</summary>
        {sides.map(({ side, name, incoming }) => (
          <div key={side.team_id}>
            <p>
              <b>{name}</b>
              {side.value_change !== null && (
                <span className="dim">
                  {" "}
                  plan score{" "}
                  <Src k="plan">
                    <span className="num">{signed(side.value_change)}</span>
                  </Src>
                </span>
              )}
            </p>
            <div className="grid-2">
              <PlanTable title="Before" r={side.before} names={names} />
              <PlanTable title="After" r={side.after} names={names} incoming={incoming} />
            </div>
          </div>
        ))}
      </details>
    </>
  );
}

function SideCard({ side, name, minGain }: { side: TradeSide; name: string; minGain: number }) {
  if (side.margin_change === null || side.wins_change === null) {
    return (
      <div className="board sunk">
        <h4>{name}</h4>
        <p>{side.after.lock_error ?? side.before.lock_error}</p>
      </div>
    );
  }
  const tone = side.margin_change >= minGain ? "mint" : side.margin_change <= -minGain ? "ball" : "dim";
  return (
    <div className="board sunk trade-side">
      <h4 className="with-media">
        <TeamLogo id={side.team_id} size={22} /> {name}
      </h4>
      <p>
        <Src k="trade">
          <b className={`num ${tone}`}>{signed(side.margin_change, 2)}</b>
        </Src>{" "}
        points in an average game
      </p>
      <p>
        <Src k="trade">
          <b className={`num ${tone}`}>{signed(side.wins_change, 2)}</b>
        </Src>{" "}
        wins over {gameCount(side.games_left)} left <span className="dim">({side.wins_left.toFixed(1)} expected now)</span>
      </p>
      {side.bench_instead && <p className="dim">Compared with leaving the sent players on the bench, which needs no trade.</p>}
    </div>
  );
}

// The players of one team with a prediction, each with a tick box. Our own players also have a Keep button.
function Picks({
  r,
  what,
  legend,
  picked,
  onToggle,
  kept,
  onKeep,
}: {
  r: Resource<GamePlayers>;
  what: string;
  legend: string;
  picked: string[];
  onToggle: (id: string) => void;
  kept?: string[];
  onKeep?: (id: string) => void;
}) {
  return (
    <Await r={r} what={what}>
      {(d) => (
        <div className="scroll">
          <fieldset className="trade-picks">
            <legend className="sr-only">{legend}</legend>
            {d.players
              .filter((p) => p.prediction)
              .map((p) => (
                <div key={p.player_id}>
                  <label>
                    <input type="checkbox" checked={picked.includes(p.player_id)} onChange={() => onToggle(p.player_id)} />
                    <PlayerAvatar id={p.player_id} size={30} />
                    <span>
                      {p.name} <span className="dim">{p.position}</span> {p.availability === 0 && <span className="badge bad">Out</span>}
                    </span>
                  </label>
                  {onKeep && (
                    <button className="btn small" aria-pressed={kept?.includes(p.player_id)} aria-label={`Keep ${p.name}`} onClick={() => onKeep(p.player_id)}>
                      Keep
                    </button>
                  )}
                </div>
              ))}
          </fieldset>
        </div>
      )}
    </Await>
  );
}

function PlanTable({ title, r, names, incoming = [] }: { title: string; r: PlanResult; names: Map<string, string>; incoming?: string[] }) {
  if (!r.plan) return <Empty title={title}>{r.lock_error}</Empty>;
  return (
    <div className="board sunk">
      <table className="table">
        <caption>{title}</caption>
        <tbody>
          {r.plan.minutes.map((m) => (
            <tr key={m.player_id}>
              <td>
                {lastName(names.get(m.player_id) ?? m.player_id)} {incoming.includes(m.player_id) && <span className="badge info">new</span>}
              </td>
              <td className="r num">{m.minutes}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
