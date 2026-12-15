import { useState } from "react";
import { getCatalogue, getInjuryAudit, getTableRows, getTableSummary, getTables } from "../api";
import { Await, Empty, Segmented, Term } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { bytes, pct } from "../lib/format";

type Kind = "raw" | "processed" | "features";
const PAGE = 25;

export function DataView() {
  const catalogue = useResource(getCatalogue, []);
  const audit = useResource(getInjuryAudit, []);
  const total = catalogue.data?.reduce((a, s) => a + s.size_bytes, 0) ?? 0;
  return (
    <div className="page">
      <section className="answer">
        <div>
          <h1>
            {catalogue.data ? (
              <>
                <b>{catalogue.data.length}</b> sources, {bytes(total)} of CSV feed the models.
              </>
            ) : (
              <>What feeds the models</>
            )}
          </h1>
          <p className="sub">
            Regular season games from 2019-20 to 2025-26. Train on 2019-20 to 2023-24, tune on 2024-25, test on 2025-26. Play-by-play is used only in offline experiments.
          </p>
        </div>
      </section>
      <div className="grid-2" style={{ gridTemplateColumns: "minmax(0, 1fr) minmax(0, 1.15fr)", alignItems: "start" }}>
        <div style={{ display: "grid", gap: 16 }}>
          <section className="board" aria-labelledby="cat-h">
            <header>
              <h2 id="cat-h">Catalogue</h2>
              <span className="note">Real file sizes and column counts</span>
            </header>
            <Await r={catalogue} what="the catalogue" isEmpty={(d) => d.length === 0} empty={<Empty title="No data files">Run data/unzip.sh to rebuild data/csv/.</Empty>}>
              {(d) => (
                <div className="scroll" style={{ maxHeight: 260 }}>
                  <table className="table">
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
                            <td className="r num">{f.column_count}</td>
                            <td className="r num">{bytes(f.size_bytes)}</td>
                            <td className="dim">{f.table ?? ""}</td>
                          </tr>
                        )),
                      )}
                    </tbody>
                  </table>
                </div>
              )}
            </Await>
          </section>
          <section className="board" aria-labelledby="inj-h">
            <header>
              <h2 id="inj-h">Injury report audit</h2>
              <span className="note">Real counts from sportsdataverse_injuries</span>
            </header>
            <Await r={audit} what="the injury audit" isEmpty={(d) => d.length === 0}>
              {(d) => (
                <table className="table">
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
                        <td className="num">
                          {a.season - 1}-{String(a.season).slice(2)}
                        </td>
                        <td className="r num">{a.rows.toLocaleString("en")}</td>
                        <td className="r num">{a.player_rows.toLocaleString("en")}</td>
                        <td className="r num">{a.player_rows ? pct(a.matched_ids / a.player_rows, 1) : "n/a"}</td>
                        <td className="r num">{a.games_with_report.toLocaleString("en")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </Await>
            <p className="faint" style={{ fontSize: 13, marginTop: 8 }}>
              Rows excluded at each <Term k="cutoff">cutoff</Term> are not counted yet: the spec asks for them, the prototype data does not hold them.
            </p>
          </section>
        </div>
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
                    {s.row_count ? `${s.row_count.toLocaleString("en")} rows in the prototype data. ` : ""}
                    {s.columns.filter((c) => c.missing_count > 0).length} columns with missing values.
                  </p>
                )
              }
            </Await>
            <Await
              r={rows}
              what="the rows"
              isEmpty={(p) => !p || p.rows.length === 0}
              empty={
                <Empty title="No rows in the prototype">
                  Raw files are too large to ship with the prototype. The real backend pages through them. Columns:{" "}
                  {ts.find((t) => t.name === name)?.columns.slice(0, 12).map((c) => c.name).join(", ")}
                  {(ts.find((t) => t.name === name)?.columns.length ?? 0) > 12 ? ", and more" : ""}.
                </Empty>
              }
            >
              {(p) =>
                p && (
                  <>
                    <div className="scroll" style={{ maxHeight: "calc(100vh - 380px)", minHeight: 200 }}>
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
