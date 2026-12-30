import { useState } from "react";
import { Link } from "react-router-dom";
import { getTradePlayers, postTrade, postTradeSearch, type FoundTrade, type GamePlayers, type PlanResult, type SeasonGame, type TradeRequest, type TradeResult, type TradeSearchRequest, type TradeSide } from "../api";
import { PlayerAvatar, TeamLogo } from "../components/Media";
import { Await, Empty, Segmented, Src } from "../components/ui";
import { useTradeHunt, type HuntedTrade } from "../hooks/useTradeHunt";
import { useResource, type Resource } from "../hooks/useResource";
import { gameCount, lastName } from "../lib/format";
import { useReplay } from "../state/replay";

const VERDICT: Record<TradeResult["verdict"], { title: string; tone: string }> = {
  both_gain: { title: "Good for both teams", tone: "ok" },
  only_you: { title: "Good for you, but they would say no", tone: "warn" },
  no_gain: { title: "You gain nothing", tone: "warn" },
  you_lose: { title: "Bad for you", tone: "bad" },
  no_plan: { title: "This trade is not possible", tone: "bad" },
};
// The same answers when neither team wins or loses half a game: a strong word would mislead.
const TINY: Partial<typeof VERDICT> = {
  both_gain: { title: "A little good for both teams", tone: "ok" },
  only_you: { title: "A little good for you, not for them", tone: "warn" },
  you_lose: { title: "A little bad for you", tone: "warn" },
};
const SMALL = 0.5; // under half a win over the games left, a change is "about the same"

export function TradesView() {
  const { nextGame } = useReplay();
  if (!nextGame) {
    return (
      <div className="page">
        <Empty title="No game left for a trade" action={<Link className="btn" to="/">Choose an earlier day</Link>}>
          The season is over on the day you chose.
        </Empty>
      </div>
    );
  }
  return <Trades key={nextGame.game_id} game={nextGame} />; // the key clears the picks when the game changes
}

function Trades({ game }: { game: SeasonGame }) {
  const { team, teams } = useReplay();
  const [partnerId, setPartnerId] = useState(game.opponent_id);
  const [mode, setMode] = useState<Mode>("find");
  const partners = Object.entries(teams)
    .filter(([id]) => id !== team.id)
    .sort(([, a], [, b]) => a.city.localeCompare(b.city) || a.name.localeCompare(b.name));
  return (
    <div className="page">
      <section className="answer">
        <div>
          <h1>Is there a trade that helps {team.city}?</h1>
          <p className="sub">
            Use this to start a talk, not to decide. It does not know salaries, contracts or the trade deadline, and real trades of 6 seasons did not prove its estimates.
          </p>
        </div>
      </section>
      <div className="office-trade-bar">
        <Segmented
          label="What to do"
          value={mode}
          onChange={setMode}
          options={[
            { value: "find", label: "Search 1 team" },
            { value: "all", label: "Search every team" },
            { value: "judge", label: "Test my own idea" },
          ]}
        />
        {mode !== "all" && (
          <label>
            <span className="dim">Trade with</span>
            <select className="select" value={partnerId} onChange={(e) => setPartnerId(e.target.value)}>
              {partners.map(([id, t]) => (
                <option key={id} value={id}>
                  {t.city} {t.name}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      {mode === "all" ? <EveryTeam game={game} partners={partners.map(([id]) => id)} /> : <Desk key={`${partnerId}-${mode}`} game={game} partnerId={partnerId} mode={mode} />}
    </div>
  );
}

type Mode = "find" | "all" | "judge";
type Question = { kind: "judge"; body: TradeRequest } | { kind: "find"; body: TradeSearchRequest };

const MOST_WANTED = 2; // the search swaps 1 or 2 players
const toggled = (list: string[], id: string) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);

// The 2 rosters and the answer, for 1 partner team. A tick means 1 thing in each mode:
// find: players to keep and players to get. judge: players to send and players to get.
function Desk({ game, partnerId, mode }: { game: SeasonGame; partnerId: string; mode: Exclude<Mode, "all"> }) {
  const { team, opponent } = useReplay();
  const partner = opponent(partnerId);
  const ours = useResource(() => getTradePlayers(team.id, game.game_id, team.id), [team.id]);
  const theirs = useResource(() => getTradePlayers(team.id, game.game_id, partnerId), [team.id]);
  const [mine, setMine] = useState<string[]>([]);
  const [wanted, setWanted] = useState<string[]>([]);
  const [question, setQuestion] = useState<Question | null>(null); // the question on screen; a new pick clears it
  const names = new Map([...(ours.data?.players ?? []), ...(theirs.data?.players ?? [])].map((p) => [p.player_id, p.name]));
  const find = mode === "find";
  const tooMany = find && wanted.length > MOST_WANTED;
  const loaded = ours.data !== null && theirs.data !== null; // the answer needs the names of both lists
  const ready = loaded && (find ? !tooMany : mine.length > 0 && wanted.length > 0);

  return (
    <div className="trades-grid fill">
      <section className="board" aria-labelledby="send-h">
        <header>
          <h2 id="send-h" className="with-media">
            <TeamLogo id={team.id} size={26} /> {find ? "1. Who must stay?" : "1. Who do you send?"}
          </h2>
          <span className="note">{find ? "Tick the players you will not trade. You can skip this." : `Tick the ${team.name} players who leave.`}</span>
        </header>
        <Picks
          r={ours}
          what={`${team.name} players`}
          legend={find ? "Players who must stay" : "Players to send"}
          picked={mine}
          onToggle={(id) => {
            setMine((l) => toggled(l, id));
            setQuestion(null);
          }}
        />
      </section>
      <section className="board" aria-labelledby="get-h">
        <header>
          <h2 id="get-h" className="with-media">
            <TeamLogo id={partnerId} size={26} /> {find ? "2. Who do you want?" : "2. Who do you get?"}
          </h2>
          <span className="note">{find ? `Tick up to ${MOST_WANTED} ${partner.name} players. You can skip this.` : `Tick the ${partner.name} players who come.`}</span>
        </header>
        <Picks
          r={theirs}
          what={`${partner.name} players`}
          legend="Players to get"
          picked={wanted}
          onToggle={(id) => {
            setWanted((l) => toggled(l, id));
            setQuestion(null);
          }}
        />
      </section>

      <section className="board" aria-labelledby="res-h">
        <header>
          <h2 id="res-h">3. The answer</h2>
          {question && <span className="note">Tick another player to ask again.</span>}
        </header>
        <div className="scroll">
          {!question ? (
            <div className="office-ready">
              <p>
                {find ? (
                  <>
                    The app looks for a swap of 1 or 2 players that helps the {team.name} and the {partner.name}, so both could say yes.
                    {mine.length > 0 && ` It keeps ${players(mine, names)}${stop(players(mine, names))}`}
                    {wanted.length > 0 && !tooMany && ` You get ${players(wanted, names)}${stop(players(wanted, names))}`}
                  </>
                ) : mine.length || wanted.length ? (
                  <>
                    You send <b>{players(mine, names)}</b> and get <b>{players(wanted, names)}</b>{stop(players(wanted, names))}
                  </>
                ) : (
                  <>Tick at least 1 player on each side. The app then plans the minutes of both teams with the trade and without it.</>
                )}
              </p>
              {tooMany && <p className="office-warn">Tick {MOST_WANTED} {partner.name} players at most.</p>}
              <button
                className="btn primary"
                disabled={!ready}
                onClick={() =>
                  setQuestion(
                    find ? { kind: "find", body: { partner_id: partnerId, untouchable: mine, wanted } } : { kind: "judge", body: { partner_id: partnerId, send: mine, receive: wanted } },
                  )
                }
              >
                {find ? `Find a trade with the ${partner.name}` : "Test this trade"}
              </button>
              <p className="faint office-small">{find ? "This takes about 5 seconds, or longer on a busy computer." : "This takes a few seconds."}</p>
            </div>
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

// Which team to call: the search with each of the other teams, with the trades that help both sides.
function EveryTeam({ game, partners }: { game: SeasonGame; partners: string[] }) {
  const { team } = useReplay();
  const ours = useResource(() => getTradePlayers(team.id, game.game_id, team.id), [team.id]);
  const [mine, setMine] = useState<string[]>([]);
  const [keep, setKeep] = useState<string[] | null>(null); // the players of the search on screen; a new pick clears it
  return (
    <div className="trades-grid trades-all fill">
      <section className="board" aria-labelledby="keep-h">
        <header>
          <h2 id="keep-h" className="with-media">
            <TeamLogo id={team.id} size={26} /> 1. Who must stay?
          </h2>
          <span className="note">Tick the players you will not trade. You can skip this.</span>
        </header>
        <Picks
          r={ours}
          what={`${team.name} players`}
          legend="Players who must stay"
          picked={mine}
          onToggle={(id) => {
            setMine((l) => toggled(l, id));
            setKeep(null);
          }}
        />
      </section>
      <section className="board" aria-labelledby="call-h">
        <header>
          <h2 id="call-h">2. Which team can you call?</h2>
          {keep && <span className="note">Tick another player to ask again.</span>}
        </header>
        <div className="scroll">
          {keep ? (
            <Hunt key={keep.join()} gameId={game.game_id} partners={partners} untouchable={keep} />
          ) : (
            <div className="office-ready">
              <p>The app looks for a swap of 1 or 2 players with each of the {partners.length} other teams. It shows only the ones that help both sides.</p>
              <button className="btn primary" onClick={() => setKeep([...mine].sort())}>
                Search all {partners.length} teams
              </button>
              <p className="faint office-small">This takes about 2 minutes. The trades appear as soon as the app finds them.</p>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

function Hunt({ gameId, partners, untouchable }: { gameId: string; partners: string[]; untouchable: string[] }) {
  const { team, opponent } = useReplay();
  const hunt = useTradeHunt(team.id, gameId, partners, untouchable);
  const [picked, setPicked] = useState<string | null>(null); // by name: a better trade can come before it in the list
  const keyOf = (t: HuntedTrade) => [t.partnerId, ...t.trade.send, ...t.trade.receive].join();
  const shown = hunt.found.find((t) => keyOf(t) === picked) ?? hunt.found[0];
  const known = withNames(new Map(), hunt.found.map((t) => t.trade.result));
  const teamsFound = new Set(hunt.found.map((t) => t.partnerId)).size;
  const count = `${teamsFound} of ${hunt.searched} teams ${teamsFound === 1 ? "has" : "have"} a trade that helps both sides`;
  return (
    <>
      <p role="status">{hunt.done ? <b>{count}.</b> : <>Searched {hunt.searched} of {partners.length} teams. {hunt.searched > 0 && `${count} so far.`}</>}</p>
      {!hunt.done && <progress className="hunt-bar" max={partners.length} value={hunt.searched} aria-label="Teams searched" />}
      {hunt.failed.length > 0 && <p className="office-warn">No answer for {hunt.failed.map((id) => opponent(id).name).join(", ")}. Try {hunt.failed.length === 1 ? "that team" : "those teams"} in "Search 1 team".</p>}
      {hunt.done && !shown && <Empty title="No trade to propose today">{untouchable.length > 0 ? "Tick fewer players who must stay, or keep your team." : "Your best move is to keep your team."}</Empty>}
      {shown && (
        <>
          <ol className="trade-list">
            {hunt.found.map((t) => (
              <li key={keyOf(t)}>
                <button className="trade-option with-media" aria-pressed={t === shown} onClick={() => setPicked(keyOf(t))}>
                  <TeamLogo id={t.partnerId} size={22} />
                  <span>
                    <b>{opponent(t.partnerId).name}:</b> {players(t.trade.send, known)} for {players(t.trade.receive, known)}
                  </span>
                </button>
              </li>
            ))}
          </ol>
          <Verdict send={shown.trade.send} receive={shown.trade.receive} result={shown.trade.result} names={known} />
        </>
      )}
    </>
  );
}

function Judged({ gameId, body, names }: { gameId: string; body: TradeRequest; names: Map<string, string> }) {
  const { team } = useReplay();
  const r = useResource(() => postTrade(team.id, gameId, body), []);
  return (
    <Await r={r} what="the answer. The app plans the minutes of both teams, with the trade and without it">
      {(result) => <Verdict send={body.send} receive={body.receive} result={result} names={withNames(names, [result])} />}
    </Await>
  );
}

function Found({ gameId, body, names }: { gameId: string; body: TradeSearchRequest; names: Map<string, string> }) {
  const { team, opponent } = useReplay();
  const r = useResource(() => postTradeSearch(team.id, gameId, body), []);
  const [at, setAt] = useState(0);
  const partner = opponent(body.partner_id).name;
  return (
    <Await r={r} what="the answer. The app tries every swap of 1 or 2 players, then plans the minutes of both teams for the best ones">
      {(d) => {
        const trade = d.trades[at];
        const known = withNames(names, d.trades.map((t) => t.result));
        const counts = `The app tried ${d.swaps.toLocaleString("en-US")} swaps and planned the minutes of both teams for the best ${d.checked}.`;
        if (!trade) {
          return (
            <Empty title={`No trade found that helps both the ${team.name} and the ${partner}`}>
              {counts} {body.untouchable.length + body.wanted.length > 0 ? "Tick fewer players, or choose another team above." : "Choose another team above, or test your own idea."}
            </Empty>
          );
        }
        return (
          <>
            {d.trades.length > 1 && (
              <ol className="trade-list">
                {d.trades.map((t, i) => (
                  <li key={`${t.send.join()}-${t.receive.join()}`}>
                    <button className="trade-option" aria-pressed={i === at} onClick={() => setAt(i)}>
                      <b>{i + 1}.</b> {players(t.send, known)} for {players(t.receive, known)}
                    </button>
                  </li>
                ))}
              </ol>
            )}
            <Verdict send={trade.send} receive={trade.receive} result={trade.result} names={known} />
            <p className="faint office-small" style={{ marginTop: 10 }}>{counts}</p>
          </>
        );
      }}
    </Await>
  );
}

const players = (ids: FoundTrade["send"], names: Map<string, string>) => ids.map((id) => nameOf(names, id)).join(" and ") || "nobody";
const nameOf = (names: Map<string, string>, id: string) => names.get(id) ?? "Unknown"; // never an id on screen
// The names of the lists and the ones inside the answer, so the answer never waits for a list.
const withNames = (names: Map<string, string>, results: TradeResult[]) =>
  new Map([...names, ...results.flatMap((r) => [r.ours.before, r.theirs.before, r.ours.after, r.theirs.after]).flatMap((plan) => plan.players.map((p) => [p.player_id, p.name] as const))]);
const stop = (text: string) => (text.endsWith(".") ? "" : "."); // "Kevin Porter Jr." already ends with one

function Verdict({ send, receive, result, names }: { send: string[]; receive: string[]; result: TradeResult; names: Map<string, string> }) {
  const { team, opponent } = useReplay();
  const sides = [
    { side: result.ours, name: team.name, incoming: receive },
    { side: result.theirs, name: opponent(result.theirs.team_id).name, incoming: send },
  ];
  const tiny = result.verdict !== "no_plan" && sides.every(({ side }) => side.wins_change !== null && Math.abs(side.wins_change) < SMALL);
  const { title, tone } = (tiny && TINY[result.verdict]) || VERDICT[result.verdict];
  return (
    <>
      <h3 className="trade-verdict">
        <span className={`badge ${tone}`}>{title}</span>
      </h3>
      <p>
        The {team.name} send <b>{players(send, names)}</b> and get <b>{players(receive, names)}</b>{stop(players(receive, names))}{tiny && " The change is very small for both teams."}
      </p>
      <div className="grid-2">
        {sides.map(({ side, name, incoming }) => (
          <SideCard key={side.team_id} side={side} name={name} minGain={result.min_gain} names={names} incoming={incoming} />
        ))}
      </div>
      <details className="trade-plans">
        <summary>All minutes, before and after</summary>
        {sides.map(({ side, name, incoming }) => (
          <div key={side.team_id}>
            <p style={{ marginTop: 10 }}>
              <b>{name}</b>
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

// A change of wins in words: a small one is "about the same", never a number that looks exact.
function winsWords(change: number, games: number) {
  const n = Math.abs(change);
  if (n < SMALL) return "About the same number of wins";
  return `About ${n.toFixed(1)} ${change > 0 ? "more" : "fewer"} wins in the ${gameCount(games)} left`;
}

function SideCard({ side, name, minGain, names, incoming }: { side: TradeSide; name: string; minGain: number; names: Map<string, string>; incoming: string[] }) {
  if (side.margin_change === null || side.wins_change === null) {
    return (
      <div className="board sunk">
        <h4>{name}</h4>
        <p>{side.after.lock_error ?? side.before.lock_error ?? "This team cannot fill its minutes."}</p>
      </div>
    );
  }
  const tone = Math.abs(side.wins_change) < SMALL ? "" : side.margin_change >= minGain ? "mint" : side.margin_change <= -minGain ? "ball" : "dim";
  return (
    <div className="board sunk trade-side">
      <h4 className="with-media">
        <TeamLogo id={side.team_id} size={22} /> {name}
      </h4>
      <p className={`office-wins ${tone}`}>
        <Src k="trade">{winsWords(side.wins_change, side.games_left)}</Src>
      </p>
      <p className="dim office-small">
        {Math.abs(side.margin_change).toFixed(2)} points {side.margin_change >= 0 ? "better" : "worse"} in an average game. Without the trade: about {side.wins_left.toFixed(0)} wins in {gameCount(side.games_left)}.
      </p>
      <Moves side={side} names={names} incoming={incoming} />
      {side.bench_instead && <p className="dim office-small">This team does better with the players it sends on the bench, which needs no trade. The numbers compare with that.</p>}
    </div>
  );
}

const MOVES = 4;

// The players whose minutes change the most, with the minutes before and after.
function Moves({ side, names, incoming }: { side: TradeSide; names: Map<string, string>; incoming: string[] }) {
  if (!side.before.plan || !side.after.plan) return null;
  const minutes = (r: PlanResult) => new Map(r.plan?.minutes.map((m) => [m.player_id, m.minutes]));
  const before = minutes(side.before);
  const after = minutes(side.after);
  const rows = [...new Set([...before.keys(), ...after.keys()])]
    .map((id) => ({ id, from: before.get(id) ?? 0, to: after.get(id) ?? 0 }))
    .filter((m) => m.from !== m.to)
    .sort((a, b) => Math.abs(b.to - b.from) - Math.abs(a.to - a.from))
    .slice(0, MOVES);
  if (!rows.length) return <p className="dim office-small">Nobody's minutes change.</p>;
  return (
    <>
      <h5>Minutes that change the most</h5>
      <ul className="office-moves">
        {rows.map((m) => (
          <li key={m.id}>
            <span>
              {lastName(nameOf(names, m.id))} {incoming.includes(m.id) && <span className="badge info">new</span>}
            </span>
            <span className="num">
              {m.from} to <b className={m.to > m.from ? "mint" : "ball"}>{m.to}</b> min
            </span>
          </li>
        ))}
      </ul>
    </>
  );
}

// The players of one team with a prediction, each with a tick box.
function Picks({ r, what, legend, picked, onToggle }: { r: Resource<GamePlayers>; what: string; legend: string; picked: string[]; onToggle: (id: string) => void }) {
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
                      {p.name} <span className="dim">{p.position}</span>
                    </span>
                  </label>
                  {p.availability === 0 && <span className="badge bad">Out</span>}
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
                {lastName(nameOf(names, m.player_id))} {incoming.includes(m.player_id) && <span className="badge info">new</span>}
              </td>
              <td className="r num">{m.minutes} min</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
