// Who plays: the injury report, then the chance of a classifier (docs/AVAILABILITY.md). Page: Models (Availability).
const RULE = [
  { status: "Out", plays: false },
  { status: "Any other player, with a chance to play of 60% or more", plays: true },
  { status: "Any other player, with a chance to play under 60%", plays: false },
];

export function AvailabilityRule() {
  return (
    <>
      <section className="answer">
        <div>
          <h1>Out, or a chance to play under 60%: the app leaves him out.</h1>
          <p className="sub">The chance comes from the injury report of the day before, the games that he missed and his minutes. With fewer than 8 players left, the app also counts on the next most likely ones. It can be wrong: when you know better, choose Can play or Starter in the plan.</p>
        </div>
      </section>
      <section className="board">
        <header>
          <h2>What the report says, and what the app does</h2>
          <span className="note">Your choice always wins.</span>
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
