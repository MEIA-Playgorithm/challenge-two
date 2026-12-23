import { SEASON, type PlayerHistory } from "../api";
import { TeamLogo } from "../components/Media";
import { Empty, StatusBadge } from "../components/ui";
import { day, f1, pct, season, signed } from "../lib/format";
import { useReplay } from "../state/replay";

export function Seasons({ d, onSeason }: { d: PlayerHistory; onSeason: (s: number) => void }) {
  const { opponent } = useReplay();
  const rows = d.seasons.slice().reverse();
  return (
    <section className="board">
      <header>
        <h2>Earlier seasons</h2>
        <span className="note">Regular season, per game. Pick a season to see its games.</span>
      </header>
      {rows.length === 0 ? (
        <Empty title="First NBA season">There is no earlier season for him in the data.</Empty>
      ) : (
        <div className="scroll" tabIndex={0} role="region" aria-label="Earlier seasons">
          <table className="table fold">
            <thead>
              <tr>
                <th>Season</th>
                <th>Team</th>
                <th className="r">GP</th>
                <th className="r">Min</th>
                <th className="r">Pts</th>
                <th className="r">Reb</th>
                <th className="r">Ast</th>
                <th className="r">FG%</th>
                <th className="r">3P%</th>
                <th className="r">+/-</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((s) => (
                <tr key={`${s.season_start}-${s.team_id}`} className={s.season_start === d.season_start ? "picked" : undefined}>
                  <td className="num">
                    <button className="link-button" onClick={() => onSeason(s.season_start)} aria-pressed={s.season_start === d.season_start}>
                      {season(s.season_start)}
                    </button>
                  </td>
                  <td data-label="Team">
                    <span className="with-media">
                      {s.team_id && <TeamLogo id={s.team_id} size={18} />} {s.team_id ? opponent(s.team_id).abbr : "n/a"}
                    </span>
                  </td>
                  <td className="r num" data-label="GP">{s.games}</td>
                  <td className="r num" data-label="Min">{f1(s.minutes)}</td>
                  <td className="r num" data-label="Pts">{f1(s.points)}</td>
                  <td className="r num" data-label="Reb">{f1(s.rebounds)}</td>
                  <td className="r num" data-label="Ast">{f1(s.assists)}</td>
                  <td className="r num dim" data-label="FG%">{s.fg_pct === null ? "-" : pct(s.fg_pct, 1)}</td>
                  <td className="r num dim" data-label="3P%">{s.three_pct === null ? "-" : pct(s.three_pct, 1)}</td>
                  <td data-label="+/-" className={`r num ${s.plus_minus > 0 ? "mint" : s.plus_minus < 0 ? "red" : "dim"}`}>{signed(s.plus_minus)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function Reports({ d }: { d: PlayerHistory }) {
  const out = d.reports.filter((x) => x.status === "Out").length;
  const rows = d.reports.slice().reverse();
  const gameOf = new Map(d.games.map((g) => [g.game_id, g]));
  return (
    <section className="board">
      <header>
        <h2>Injury reports</h2>
        <span className="note">
          {season(d.season_start)}: on {d.reports.length} report{d.reports.length === 1 ? "" : "s"}, out for {out}
        </span>
      </header>
      {rows.length === 0 ? (
        <Empty title="Never on the report">
          {d.season_start === SEASON ? "He was not on any injury report before the replay point." : "There is no injury report line of his for this season in the data."}
        </Empty>
      ) : (
        <div className="scroll" tabIndex={0} role="region" aria-label="Injury reports">
        <table className="table fold">
          <thead>
            <tr>
              <th>Date</th>
              <th>Status</th>
              <th>Reason</th>
              <th>Played</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((x) => {
              const g = gameOf.get(x.game_id);
              return (
                <tr key={x.game_id}>
                  <td className="num dim">{day(x.date)}</td>
                  <td>
                    <StatusBadge status={x.status} availability={x.status === "Out" ? 0 : 1} />
                  </td>
                  <td className="dim">{x.reason.replace(/^Injury\/Illness - /, "")}</td>
                  <td className="r dim">{g?.played ? `played ${f1(g.minutes)} min` : x.date >= d.before ? <span className="faint">next game</span> : "did not play"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        </div>
      )}
      <p className="faint" style={{ fontSize: 12, marginTop: 8 }}>
        A player can play after being listed as questionable.
      </p>
    </section>
  );
}
