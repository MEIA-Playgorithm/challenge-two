// The chance to play: a backend rule, not a model. Page: Models (Availability).
const RULE = [
  { status: "Out", plays: false },
  { status: "Doubtful", plays: false },
  { status: "Questionable", plays: true },
  { status: "Probable", plays: true },
  { status: "Available", plays: true },
  { status: "Not on the report", plays: true },
];

export function AvailabilityRule() {
  return (
    <>
      <section className="answer">
        <div>
          <h1>A player listed Out or Doubtful does not play. Every other listed player plays.</h1>
          <p className="sub">This is a rule, not a model. It reads the official injury report published before game day.</p>
        </div>
      </section>
      <section className="board">
        <header>
          <h2>Injury status</h2>
          <span className="note">A coach lock wins over the rule: Starter puts the player in the starting five, Out keeps him off the plan.</span>
        </header>
        <table className="table">
          <thead>
            <tr>
              <th>Status on the report</th>
              <th className="r">Plays or not</th>
            </tr>
          </thead>
          <tbody>
            {RULE.map((r) => (
              <tr key={r.status}>
                <td>{r.status}</td>
                <td className="r">
                  <span className={`badge ${r.plays ? "ok" : "bad"}`}>{r.plays ? "Plays" : "Does not play"}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
