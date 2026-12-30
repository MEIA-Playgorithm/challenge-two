import type { Evaluation } from "../api";
import { pct } from "../lib/format";
import { Src } from "./ui";

const POLICY_NAME: Record<string, string> = {
  mdp: "MDP (exact)",
  genetic: "Genetic algorithm",
  fixed: "Fixed order of the plan",
  greedy: "Best lineup of each block",
};

// The 4 policies of the substitution order on the same MDP, and their distance to it with other settings.
// Page: Models (Decisions).
export function PolicyComparison({ p }: { p: Evaluation["policies"] }) {
  const policies = [...p.policies].sort((a, b) => a.mean_gap - b.mean_gap);
  const exact = policies.find((x) => x.name === "mdp");
  const fixed = policies.find((x) => x.name === "fixed");
  return (
    <div className="settings-grid fill">
      <section className="board">
        <header>
          <h2>Does the substitution order matter?</h2>
          <span className="note">Same minutes, {p.games} games</span>
        </header>
        {fixed && exact && (
          <p style={{ marginBottom: 8 }}>
            A little. The order of the app is the best of the 4 by its own score, and a fixed order comes within {(((exact.expected - fixed.expected) / exact.expected) * 100).toFixed(2)}% of it.
          </p>
        )}
        <table className="table fold">
          <thead>
            <tr>
              <th>Method</th>
              <th className="r">Expected value</th>
              <th className="r">Below the MDP</th>
              <th className="r">Worst game</th>
              <th className="r">Lost in {p.paths} paths</th>
            </tr>
          </thead>
          <tbody>
            {policies.map((x) => (
              <tr key={x.name}>
                <td>{POLICY_NAME[x.name] ?? x.name}</td>
                <td className="r num" data-label="Expected value">
                  <Src k="evaluation" cell>
                    {x.expected.toFixed(2)}
                  </Src>
                </td>
                <td className="r num" data-label="Below the MDP">{x.mean_gap.toFixed(2)}%</td>
                <td className="r num" data-label="Worst game">{x.worst_gap.toFixed(2)}%</td>
                <td className="r num" data-label={`Lost in ${p.paths} paths`}>
                  {x.name === "mdp" ? "-" : `${x.simulated_loss.toFixed(2)} (${x.simulated_loss_low.toFixed(2)} to ${x.simulated_loss_high.toFixed(2)})`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="faint board-note">
          Every policy has the same states, lineups, chances and rewards. The genetic algorithm is the best of {p.genetic_runs} runs; 1 run is {p.mean_run_gap.toFixed(2)}% below the MDP on average. The paths are{" "}
          {p.paths} random game contexts, the same for each policy. Their 95% interval holds only the error of the simulation, not real results. A game has about {Math.round(p.mean_states).toLocaleString("en")} states, and{" "}
          {pct(p.mean_choice_states / p.mean_states)} of them have 2 or more lineups.
        </p>
      </section>
      <section className="board">
        <header>
          <h2>Distance to the MDP with other settings</h2>
          <span className="note">{p.games} games</span>
        </header>
        <table className="table fold">
          <thead>
            <tr>
              <th>Context stays</th>
              <th className="r">Fatigue</th>
              <th className="r">Genetic</th>
              <th className="r">Fixed</th>
              <th className="r">Best of each block</th>
            </tr>
          </thead>
          <tbody>
            {p.grid.map((g) => (
              <tr key={`${g.persistence} ${g.fatigue}`}>
                <td>{pct(g.persistence)}</td>
                <td className="r num" data-label="Fatigue">{pct(g.fatigue)}</td>
                <td className="r num" data-label="Genetic">{g.genetic_gap.toFixed(2)}%</td>
                <td className="r num" data-label="Fixed">{g.fixed_gap.toFixed(2)}%</td>
                <td className="r num" data-label="Best of each block">{g.greedy_gap.toFixed(2)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="faint board-note">Context stays: the chance that the game context is the same in the next block. Fatigue: the share of his value that a player loses for each block in a row.</p>
      </section>
    </div>
  );
}
