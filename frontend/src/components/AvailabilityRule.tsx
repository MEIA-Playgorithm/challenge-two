// The chance to play: a backend rule, not a model. Page: Models (Availability).
const RULE = [
  { status: "Out", plays: false },
  { status: "Doubtful", plays: false },
  { status: "Questionable", plays: true },
  { status: "Probable", plays: true },
  { status: "Available", plays: true },
  { status: "Not on the report", plays: true },
  { status: "Not on the report, and missed the last 2 games or more", plays: false },
];

export function AvailabilityRule() {
  return (
    <>
      <section className="answer">
        <div>
          <h1>Out, Doubtful, or missed the last 2 games: the app leaves him out.</h1>
          <p className="sub">A fixed rule on the official injury report of the day before the game. It can be wrong: when you know better, choose Can play or Starter in the plan.</p>
        </div>
      </section>
      <section className="board">
        <header>
          <h2>What the report says, and what the app does</h2>
          <span className="note">Your choice always wins over the rule. A player on the report as Questionable, Probable or Available plays, even after missed games.</span>
        </header>
        <table className="table">
          <thead>
            <tr>
              <th>Status on the report</th>
              <th className="r">In the plan</th>
            </tr>
          </thead>
          <tbody>
            {RULE.map((r) => (
              <tr key={r.status}>
                <td>{r.status}</td>
                <td className="r">
                  <span className={`badge ${r.plays ? "ok" : "bad"}`}>{r.plays ? "Can play" : "Left out"}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
