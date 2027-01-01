import { Bones } from "../components/Bones";
import { useState } from "react";
import { getCatalogue, getInjuryAudit, getTableRows, getTableSummary, getTables } from "../api";
import { Status } from "../components/Status";
import { Await, Empty, Segmented, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { bytes, pct, season } from "../lib/format";
import { featureName } from "../lib/models";

type Kind = "raw" | "processed" | "features";
const PAGE = 25;

// What each source folder holds, in plain words. A folder with no entry shows its name.
const SOURCE: Record<string, { name: string; what: string }> = {
  kaggle_eoinamoore_historical_nba: { name: "NBA history (Kaggle, eoinamoore)", what: "Every game, team and player box score since 1946, the schedules and the play-by-play. Most of the app reads this one." },
  sportsdataverse_injuries: { name: "Official injury reports (SportsDataverse)", what: "Who was Out, Doubtful, Questionable or Probable before each game, since December 2018." },
  kaggle_wyattowalsh_basketball: { name: "Basketball database (Kaggle, wyattowalsh)", what: "Games, draft, referees and play-by-play from 1946 to 2023. For the study of the data." },
  kaggle_nathanlauga_nba_games: { name: "NBA games (Kaggle, nathanlauga)", what: "Games and daily standings from 2003 to 2022. For the study of the data." },
  boxscorelab: { name: "Season summaries (Box Score Lab)", what: "Totals and standings of the last seasons. For the study of the data." },
};
const ORDER = Object.keys(SOURCE);
const place = (name: string) => (ORDER.includes(name) ? ORDER.indexOf(name) : ORDER.length);

// What 1 row of each table is.
const TABLE: Record<string, { label: string; row: string }> = {
  games: { label: "Games", row: "1 row is a game with its final score." },
  team_games: { label: "Teams in each game", row: "1 row is the box score of a team in a game." },
  team_statistics: { label: "Teams in each game", row: "1 row is the box score of a team in a game." },
  player_games: { label: "Players in each game", row: "1 row is the box score of a player in a game." },
  player_statistics: { label: "Players in each game", row: "1 row is the box score of a player in a game." },
  players: { label: "Players", row: "1 row is a player, with his birth date and position." },
  schedule: { label: "Schedule", row: "1 row is a scheduled game, with its start time." },
  teams: { label: "Teams", row: "1 row is a team." },
  injury_reports: { label: "Injury reports", row: "1 row is a player on the last report before the day of the game." },
  game_features: { label: "What we knew before each game", row: "1 row is a game: form, rest, rating and missing players of both teams, from earlier games only." },
  player_features: { label: "What we knew about each player", row: "1 row is a player before a game: his last 5 and 10 games, then what he really did." },
};
const tableLabel = (name: string) => TABLE[name]?.label ?? name;

const KIND_TEXT: Record<Kind, string> = {
  raw: "As we downloaded it, before any change.",
  processed: "After the cleaning. The app shows these numbers.",
  features: "What the predictions learn from.",
};

export function DataView() {
  const catalogue = useResource(getCatalogue, []);
  const audit = useResource(getInjuryAudit, []);
  const total = catalogue.data?.reduce((a, s) => a + s.size_bytes, 0) ?? 0;
  const [panel, setPanel] = useState<"files" | "injuries">("files");
  return (
    <div className="page">
      <section className="answer">
        <div>
          <h1 className="long">
            {catalogue.data ? (
              <>
                Every number starts from real NBA games: <b>{catalogue.data.length}</b> public sources, {bytes(total)}.
              </>
            ) : (
              <>Every number starts from real NBA games.</>
            )}
          </h1>
          <p className="sub">Box scores, schedules and the official injury reports. The app knows nothing that is not in these files.</p>
        </div>
      </section>
      <ol className="trust-steps" aria-label="How we prepare the data">
        <li>
          <h2>1. Keep the games that count</h2>
          <p>Only regular season games with a final score. No preseason, no playoffs, no game twice.</p>
        </li>
        <li>
          <h2>2. Make the sources agree</h2>
          <p>Games, teams and players get the same number in every file. Some seasons have no team for a player: we fill it from the game.</p>
        </li>
        <li>
          <h2>3. Stay in the past</h2>
          <p>A prediction sees only earlier games, and the last injury report from before the day of the game.</p>
        </li>
      </ol>
      <div className="data-grid fill">
        <section className="board" aria-label={panel === "files" ? "Sources" : "Injury report audit"}>
          <header>
            <h2>Where it comes from</h2>
            <div className="right">
              <Segmented
                small
                label="Sources"
                value={panel}
                onChange={setPanel}
                options={[
                  { value: "files", label: "Sources" },
                  { value: "injuries", label: "Injury reports" },
                ]}
              />
            </div>
          </header>
          {panel === "files" ? (
            <Await r={catalogue} what="the sources" isEmpty={(d) => d.length === 0} empty={<Empty title="No data files">Run data/unzip.sh to rebuild data/csv/.</Empty>}>
              {(d) => (
                <div className="scroll" tabIndex={0} role="region" aria-label="Data sources">
                  {[...d]
                    .sort((a, b) => place(a.name) - place(b.name))
                    .map((s) => (
                      <details key={s.name} className="trust-source">
                        <summary>
                          <b>{SOURCE[s.name]?.name ?? s.name}</b>
                          <span className="num">
                            {s.files.length} files, {bytes(s.size_bytes)}
                          </span>
                          {SOURCE[s.name] && <span className="trust-what">{SOURCE[s.name]?.what}</span>}
                        </summary>
                        <table className="table">
                          <thead>
                            <tr>
                              <th>File</th>
                              <th className="r">Columns</th>
                              <th className="r">Size</th>
                            </tr>
                          </thead>
                          <tbody>
                            {s.files.map((f) => (
                              <tr key={f.path}>
                                <td>{f.path.split("/")[1]}</td>
                                <td className="r num">{f.column_count}</td>
                                <td className="r num">{bytes(f.size_bytes)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </details>
                    ))}
                </div>
              )}
            </Await>
          ) : (
            <>
            <Await r={audit} what="the injury audit" isEmpty={(d) => d.length === 0}>
              {(d) => (
                <div className="scroll" tabIndex={0} role="region" aria-label="Injury reports">
                <table className="table fold">
                  <thead>
                    <tr>
                      <th>Season</th>
                      <th className="r">Lines</th>
                      <th className="r">About a player</th>
                      <th className="r">Player found</th>
                      <th className="r">Games with a report</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.map((a) => (
                      <tr key={a.season}>
                        <td className="num">{season(a.season)}</td>
                        <td className="r num" data-label="Lines">{a.rows.toLocaleString("en")}</td>
                        <td className="r num" data-label="About a player">{a.player_rows.toLocaleString("en")}</td>
                        <td className="r num" data-label="Player found">{a.player_rows ? pct(a.matched_ids / a.player_rows, 1) : "n/a"}</td>
                        <td className="r num" data-label="Games with a report">{a.games_with_report.toLocaleString("en")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                </div>
              )}
            </Await>
            <p className="faint" style={{ fontSize: 13, marginTop: 8 }}>
              Player found: the lines that name a player we can match to his games. The app then keeps only the last report before the <Term k="cutoff">day of the game</Term>.
            </p>
            </>
          )}
        </section>
        <TableBrowser />
      </div>
      <Status />
    </div>
  );
}

const missingText = (n: number) => (n === 0 ? "Nothing is missing." : `${n} ${n === 1 ? "column has" : "columns have"} missing values.`);

function TableBrowser() {
  const [kind, setKind] = useState<Kind>("processed");
  const answer = useResource(() => getTables(kind).then((list) => ({ kind, list })), [kind]);
  // The last answer stays while a new one loads: a table of the old kind does not exist in the new one.
  const tables = { ...answer, data: answer.data?.kind === kind ? answer.data.list : null };
  const [picked, setPicked] = useState<string | null>(null);
  const name = picked && tables.data?.some((t) => t.name === picked) ? picked : (tables.data?.[0]?.name ?? null);
  const [offset, setOffset] = useState(0);
  const [every, setEvery] = useState(false); // also the columns that only hold an id
  const summary = useResource(() => (name ? getTableSummary(kind, name) : Promise.resolve(null)), [kind, name]);
  const rows = useResource(() => (name ? getTableRows(kind, name, PAGE, offset) : Promise.resolve(null)), [kind, name, offset]);
  return (
    <section className="board" aria-labelledby="tab-h">
      <header>
        <h2 id="tab-h">Look at the tables</h2>
        <div className="right">
          <Segmented
            small
            label="Table kind"
            value={kind}
            onChange={(k) => {
              setKind(k);
              setPicked(null);
              setOffset(0);
            }}
            options={[
              { value: "raw", label: "Downloaded" },
              { value: "processed", label: "Cleaned" },
              { value: "features", label: "For the models" },
            ]}
          />
        </div>
      </header>
      <Await r={tables} what="the tables" isEmpty={(d) => d.length === 0}>
        {(ts) => (
          <>
            <label className="field" style={{ marginBottom: 10 }}>
              {KIND_TEXT[kind]}
              <select
                aria-label="Table"
                className="select"
                value={name ?? ""}
                onChange={(e) => {
                  setPicked(e.target.value);
                  setOffset(0);
                }}
              >
                {ts.map((t) => (
                  <option key={t.name} value={t.name}>
                    {tableLabel(t.name)} ({t.name}, {t.columns.length} columns)
                  </option>
                ))}
              </select>
            </label>
            <Await r={summary} what="the summary" frame={<p style={{ fontSize: 14, marginBottom: 8 }}>&nbsp;</p>}>
              {(s) =>
                s && (
                  <p className="dim" style={{ fontSize: 14, marginBottom: 8 }}>
                    {name && TABLE[name]?.row} {s.row_count.toLocaleString("en")} rows. {missingText(s.columns.filter((c) => c.missing_count > 0).length)}
                  </p>
                )
              }
            </Await>
            <Await
              r={rows}
              what="the rows"
              frame={<Bones n={20} />}
              isEmpty={(p) => !p || p.rows.length === 0}
              empty={<Empty title="No rows" />}
            >
              {(p) => {
                const isId = (c: string) => !every && /(^|_)id$/.test(c);
                return p && (
                  <>
                    <div className="scroll wide-data" tabIndex={0} role="region" aria-label="Table rows">
                      <table className="table num" style={{ fontSize: 13 }}>
                        <thead>
                          <tr>
                            {p.columns.filter((c) => !isId(c)).map((c) => (
                              <th key={c} title={kind === "features" ? featureName(c) : undefined}>{c}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {p.rows.map((r, i) => (
                            <tr key={i}>
                              {r.map((v, j) => isId(p.columns[j]!) ? null : (
                                <td key={j}>{v === null ? <span className="faint">missing</span> : String(v)}</td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <div style={{ display: "flex", gap: 10, alignItems: "center", marginTop: 10 }}>
                      <button className="btn small" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
                        Previous
                      </button>
                      <span className="dim num">
                        Rows {offset + 1} to {Math.min(p.total, offset + PAGE)} of {p.total.toLocaleString("en")}
                      </span>
                      <button className="btn small" disabled={offset + PAGE >= p.total} onClick={() => setOffset(offset + PAGE)}>
                        Next
                      </button>
                      {p.columns.some((c) => /(^|_)id$/.test(c)) && (
                        <label className="every-column">
                          <input type="checkbox" checked={every} onChange={(e) => setEvery(e.target.checked)} /> Show every column
                        </label>
                      )}
                    </div>
                  </>
                );
              }}
            </Await>
          </>
        )}
      </Await>
    </section>
  );
}
