import { useState } from "react";
import { getCatalogue, getInjuryAudit, getTableRows, getTableSummary, getTables } from "../api";
import { Await, Empty, Segmented, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { bytes, pct, season } from "../lib/format";

type Kind = "raw" | "processed" | "features";
const PAGE = 25;

export function DataView() {
  const catalogue = useResource(getCatalogue, []);
  const audit = useResource(getInjuryAudit, []);
  const total = catalogue.data?.reduce((a, s) => a + s.size_bytes, 0) ?? 0;
  const used = catalogue.data?.reduce((a, s) => a + s.files.reduce((b, f) => b + (f.table ? f.size_bytes : 0), 0), 0) ?? 0;
  const [panel, setPanel] = useState<"files" | "injuries">("files");
  return (
    <div className="page">
      <section className="answer">
        <div>
          <h1>
            {catalogue.data ? (
              <>
                <b>{catalogue.data.length}</b> sources, {bytes(total)} of CSV. The app reads {bytes(used)} and the injury reports.
              </>
            ) : (
              <>What feeds the models</>
            )}
          </h1>
          <p className="sub">
            The game result model trains on 2019-20 to 2023-24 and the player model on 2014-15 to 2023-24. Both are validated on 2024-25 and tested on 2025-26.
          </p>
        </div>
      </section>
      <div className="data-grid fill">
        <section className="board" aria-label={panel === "files" ? "Catalogue" : "Injury report audit"}>
          <header>
            <Segmented
              label="Sources"
              value={panel}
              onChange={setPanel}
              options={[
                { value: "files", label: "Files" },
                { value: "injuries", label: "Injury reports" },
              ]}
            />
            <span className="note">{panel === "files" ? "File sizes and column counts" : "Injury report audit, counts from sportsdataverse_injuries"}</span>
          </header>
          {panel === "files" ? (
            <Await r={catalogue} what="the catalogue" isEmpty={(d) => d.length === 0} empty={<Empty title="No data files">Run data/unzip.sh to rebuild data/csv/.</Empty>}>
              {(d) => (
                <div className="scroll" tabIndex={0} role="region" aria-label="Data files">
                  <table className="table fold">
                    <thead>
                      <tr>
                        <th>File</th>
                        <th className="r">Columns</th>
                        <th className="r">Size</th>
                        <th>Table</th>
                      </tr>
                    </thead>
                    <tbody>
                      {d.flatMap((s) =>
                        s.files.map((f) => (
                          <tr key={f.path}>
                            <td title={f.path}>
                              {f.path.split("/")[1]}
                              <div className="sub">{s.name}</div>
                            </td>
                            <td className="r num" data-label="Columns">{f.column_count}</td>
                            <td className="r num" data-label="Size">{bytes(f.size_bytes)}</td>
                            <td className="dim" data-label={f.table ? "Table" : undefined}>{f.table ?? ""}</td>
                          </tr>
                        )),
                      )}
                    </tbody>
                  </table>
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
                      <th className="r">Rows</th>
                      <th className="r">Player rows</th>
                      <th className="r">Matched player id</th>
                      <th className="r">Games with a report</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.map((a) => (
                      <tr key={a.season}>
                        <td className="num">{season(a.season)}</td>
                        <td className="r num" data-label="Rows">{a.rows.toLocaleString("en")}</td>
                        <td className="r num" data-label="Player rows">{a.player_rows.toLocaleString("en")}</td>
                        <td className="r num" data-label="Matched player id">{a.player_rows ? pct(a.matched_ids / a.player_rows, 1) : "n/a"}</td>
                        <td className="r num" data-label="Games with a report">{a.games_with_report.toLocaleString("en")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                </div>
              )}
            </Await>
            <p className="faint" style={{ fontSize: 13, marginTop: 8 }}>
              The audit does not count the rows left out at each <Term k="cutoff">cutoff</Term>.
            </p>
            </>
          )}
        </section>
        <TableBrowser />
      </div>
    </div>
  );
}

function TableBrowser() {
  const [kind, setKind] = useState<Kind>("processed");
  const tables = useResource(() => getTables(kind), [kind]);
  const [picked, setPicked] = useState<string | null>(null);
  const name = picked && tables.data?.some((t) => t.name === picked) ? picked : (tables.data?.[0]?.name ?? null);
  const [offset, setOffset] = useState(0);
  const summary = useResource(() => (name ? getTableSummary(kind, name) : Promise.resolve(null)), [kind, name]);
  const rows = useResource(() => (name ? getTableRows(kind, name, PAGE, offset) : Promise.resolve(null)), [kind, name, offset]);
  return (
    <section className="board" aria-labelledby="tab-h">
      <header>
        <h2 id="tab-h">Tables</h2>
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
              { value: "raw", label: "Raw" },
              { value: "processed", label: "Processed" },
              { value: "features", label: "Features" },
            ]}
          />
        </div>
      </header>
      <Await r={tables} what="the tables" isEmpty={(d) => d.length === 0}>
        {(ts) => (
          <>
            <label className="field" style={{ marginBottom: 10 }}>
              Table
              <select
                className="select"
                value={name ?? ""}
                onChange={(e) => {
                  setPicked(e.target.value);
                  setOffset(0);
                }}
              >
                {ts.map((t) => (
                  <option key={t.name} value={t.name}>
                    {t.name} ({t.columns.length} columns)
                  </option>
                ))}
              </select>
            </label>
            <Await r={summary} what="the summary">
              {(s) =>
                s && (
                  <p className="dim" style={{ fontSize: 14, marginBottom: 8 }}>
                    {s.row_count.toLocaleString("en")} rows.{" "}
                    {s.columns.filter((c) => c.missing_count > 0).length} columns with missing values.
                  </p>
                )
              }
            </Await>
            <Await
              r={rows}
              what="the rows"
              isEmpty={(p) => !p || p.rows.length === 0}
              empty={<Empty title="No rows" />}
            >
              {(p) =>
                p && (
                  <>
                    <div className="scroll wide-data" tabIndex={0} role="region" aria-label="Table rows">
                      <table className="table num" style={{ fontSize: 13 }}>
                        <thead>
                          <tr>
                            {p.columns.map((c) => (
                              <th key={c}>{c}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {p.rows.map((r, i) => (
                            <tr key={i}>
                              {r.map((v, j) => (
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
                    </div>
                  </>
                )
              }
            </Await>
          </>
        )}
      </Await>
    </section>
  );
}
