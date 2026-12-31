import { useRef, useState, type ReactNode } from "react";
import { useTeamSwitch } from "../state/entrance";
import { useReplay } from "../state/replay";
import { TeamLogo } from "./Media";

// The teams as accounts: the recent ones first, with the place where the coach left them, then every team.
export function TeamSwitcher({ className, label, children }: { className: string; label: string; children: ReactNode }) {
  const { team, teams, accounts } = useReplay();
  const { go: enter } = useTeamSwitch();
  const sheet = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const [find, setFind] = useState("");
  const recent = accounts.filter((a) => a.teamId !== team.id && teams[a.teamId]).slice(0, 4);
  const all = Object.entries(teams)
    .filter(([, t]) => `${t.city} ${t.city === "LA" ? "Los Angeles" : ""} ${t.name}`.toLowerCase().includes(find.trim().toLowerCase()))
    .sort(([, a], [, b]) => `${a.city} ${a.name}`.localeCompare(`${b.city} ${b.name}`));
  const go = (id: string, pressed: HTMLElement) => {
    if (id !== team.id) enter(id, pressed.querySelector(".team-logo") ?? pressed); // before the sheet closes, while the logo has a place
    sheet.current?.close();
  };
  return (
    <>
      <button
        className={className}
        aria-haspopup="dialog"
        aria-label={label}
        onClick={() => {
          setFind("");
          setOpen(true);
          sheet.current?.showModal();
          if (window.matchMedia("(hover: hover)").matches) window.setTimeout(() => sheet.current?.querySelector<HTMLInputElement>(".switcher-find")?.focus(), 0);
        }}
      >
        {children}
      </button>
      <dialog ref={sheet} className="switcher" aria-label="Switch team" onClose={() => setOpen(false)} onClick={(e) => e.target === e.currentTarget && sheet.current?.close()}>
        {open && (
          <div>
            <div className="switcher-now">
              <TeamLogo id={team.id} size={64} />
              <span>
                <b>
                  {team.city} {team.name}
                </b>
                You are here
              </span>
              <button className="btn small" onClick={() => sheet.current?.close()}>
                Close
              </button>
            </div>
            {recent.length > 0 && (
              <ul className="switcher-recent">
                {recent.map((a) => (
                  <li key={a.teamId}>
                    <button onClick={(e) => go(a.teamId, e.currentTarget)}>
                      <TeamLogo id={a.teamId} size={46} />
                      <span>
                        <b>
                          {teams[a.teamId]!.city} {teams[a.teamId]!.name}
                        </b>
                        {a.note}
                      </span>
                      {a.gamePlan?.tried.some((t) => t.own) && <em>Your plan</em>}
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <input className="switcher-find" type="search" placeholder="Find a team" aria-label="Find a team" value={find} onChange={(e) => setFind(e.target.value)} />
            <ul className="switcher-all">
              {all.map(([id, t]) => (
                <li key={id}>
                  <button onClick={(e) => go(id, e.currentTarget)} aria-current={id === team.id ? "true" : undefined}>
                    <TeamLogo id={id} size={48} />
                    {t.name}
                    <span className="sr-only"> ({t.city})</span>
                  </button>
                </li>
              ))}
              {all.length === 0 && <li>No team with this name</li>}
            </ul>
          </div>
        )}
      </dialog>
    </>
  );
}
