import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { SEASON, getPlayerHistory, type PlayerHistory } from "../api";
import { PlayerAvatar, TeamLogo, headshotUrl } from "../components/Media";
import { SeasonPicker } from "../components/SeasonPicker";
import { PlayerFrame } from "../components/Frame";
import { Await, Empty, Segmented, StatusBadge } from "../components/ui";
import { useResource } from "../hooks/useResource";
import { addDaysIso, day, f1, season } from "../lib/format";
import { teamColor } from "../lib/teams";
import { useReplay } from "../state/replay";
import { Reports, Seasons } from "./PlayerCareer";
import { PlayerGames } from "./PlayerGames";
import { GameByGame, METRICS, NextGame, SeasonCard, knowsStarts, mean, type Metric } from "./PlayerSeason";

const VIEWS = ["season", "games", "career"] as const;
type View = (typeof VIEWS)[number];

export function PlayerView() {
  const { playerId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const { team, nextGame, games } = useReplay();
  const before = nextGame?.date ?? addDaysIso(games[games.length - 1]?.date ?? "2026-04-13", 1);
  const asked = Number(params.get("season"));
  const picked = Number.isInteger(asked) && asked > 1940 && asked < SEASON ? asked : SEASON;
  const r = useResource(() => getPlayerHistory(team.id, playerId, before, picked === SEASON ? undefined : picked), [team.id, playerId, before, picked]);
  const pick = (s: number) =>
    setParams((p) => {
      if (s === SEASON) p.delete("season");
      else p.set("season", String(s));
      return p;
    });
  const view = VIEWS.find((v) => v === params.get("view")) ?? "season";
  const setView = (v: View) =>
    setParams(
      (p) => {
        p.set("view", v);
        return p;
      },
      { replace: true },
    );
  return (
    <div className="page">
      <nav className="crumbs" aria-label="Breadcrumb">
        <Link className="crumb-back" to="/season?tab=roster" aria-label="Back to the roster">
          <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
            <path d="M10 3 5 8l5 5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </Link>
        <Link to="/season">Season</Link>
        <span className="crumb-sep" aria-hidden="true">/</span>
        <Link to="/season?tab=roster">Roster</Link>
        <span className="crumb-sep" aria-hidden="true">/</span>
        <span aria-current="page">{r.data?.name ?? "Player"}</span>
      </nav>
      <Await r={r} what="the player" frame={<PlayerFrame />}>
        {(d) => <Profile d={d} onSeason={pick} view={view} setView={setView} />}
      </Await>
    </div>
  );
}

function Profile({ d, onSeason, view, setView }: { d: PlayerHistory; onSeason: (s: number) => void; view: View; setView: (v: View) => void }) {
  const { team: mine, nextGame, opponent } = useReplay();
  const current = d.season_start === SEASON;
  useEffect(() => {
    document.title = `${d.name} - Playgorithm`;
  }, [d.name]);
  const seasonRows = d.seasons.filter((s) => s.season_start === d.season_start);
  const choices = [SEASON, ...Array.from(new Set(d.seasons.map((s) => s.season_start))).sort((a, b) => b - a)];
  const played = d.games.filter((g) => g.played);
  const last = d.games[d.games.length - 1];
  const teamId = last?.team_id ?? seasonRows[seasonRows.length - 1]?.team_id ?? mine.id;
  const team = opponent(teamId);
  const avg = (k: Metric, gs = played) => mean(gs.map((g) => g[k]));
  const last5 = played.slice(-5);
  const todayReport = current && nextGame ? d.reports.find((x) => x.game_id === nextGame.game_id) : undefined;
  const startsKnown = knowsStarts(d.games, current);
  const missed = d.games.filter((g) => !g.played).length;
  // A star who is out since the summer: his last season says more than an empty card.
  const absent = current && played.length === 0;
  const lastSeason = absent ? d.seasons.filter((s) => s.season_start < SEASON).sort((a, b) => b.season_start - a.season_start || b.games - a.games)[0] : undefined;

  return (
    <>
      <div className="player-top">
      <section className="answer player-hero" style={{ ["--team" as string]: teamColor(teamId) }}>
        <HeroBackdrop id={d.player_id} />
        <PlayerAvatar id={d.player_id} size={72} label={d.name} />
        <div className="hero-text">
          <h1>{d.name}</h1>
          <p className="sub keep with-media">
            <TeamLogo id={teamId} size={20} /> {team.city} {team.name}
            <span className="faint">·</span> {d.position ?? "Position not known"}
            {d.age !== null && (
              <>
                <span className="faint">·</span> {d.age} years
              </>
            )}
            {todayReport && <StatusBadge status={todayReport.status} availability={todayReport.status === "Out" ? 0 : 1} />}
          </p>
        </div>
        <div className="aside">
          <SeasonPicker value={d.season_start} choices={choices} seasons={d.seasons} onChange={onSeason} />
        </div>
      </section>

      <section className="board player-line">
        <header>
          <h2>{lastSeason ? `Last played in ${season(lastSeason.season_start)}` : `Season ${season(d.season_start)}`}</h2>
          <span className="note with-media">
            {lastSeason ? `No minutes yet in ${season(SEASON)}.` : current ? `Until ${day(d.before)}.` : "Regular season"}
            {!current &&
              seasonRows.map((s, i) => (
                <span key={s.team_id} className="with-media">
                  {i === 0 ? "with" : "and"} {s.team_id && <TeamLogo id={s.team_id} size={16} />}
                  {s.team_id ? opponent(s.team_id).abbr : "n/a"}
                </span>
              ))}
            <span>Average per game he played.</span>
          </span>
          {!current && (
            <div className="right">
              <button className="btn small" onClick={() => onSeason(SEASON)}>
                Back to {season(SEASON)}
              </button>
            </div>
          )}
        </header>
        {lastSeason ? (
          <div className="stats">
            <div className="stat">
              <small>Games</small>
              <strong className="num">{lastSeason.games}</strong>
            </div>
            {METRICS.map((m) => (
              <div className="stat" key={m.id}>
                <small>{m.label}</small>
                <strong className="num">{f1(lastSeason[m.id])}</strong>
              </div>
            ))}
          </div>
        ) : played.length === 0 ? (
          <Empty title="No minutes">{current ? "He has not played yet this season." : "There is no game of his in this season in the data."}</Empty>
        ) : (
          <div className="stats">
            <div className="stat">
              <small>Games</small>
              <strong className="num">{played.length}</strong>
              <small>{[startsKnown ? `${played.filter((g) => g.start).length} starts` : "", missed ? `${missed} not played` : ""].filter(Boolean).join(", ")}</small>
            </div>
            {METRICS.map((m) => {
              const all = avg(m.id);
              const recent = avg(m.id, last5);
              const diff = recent - all;
              return (
                <div className="stat" key={m.id}>
                  <small>{m.label}</small>
                  <strong className="num">{f1(all)}</strong>
                  <small className={Math.abs(diff) < 0.5 ? "faint" : diff > 0 ? "mint" : "red"}>
                    last 5: {f1(recent)}{Math.abs(diff) < 0.5 ? "" : diff > 0 ? ", up" : ", down"}
                  </small>
                </div>
              );
            })}
          </div>
        )}
      </section>

      </div>

      <div className="office-views">
      <Segmented
        label="Player views"
        value={view}
        onChange={setView}
        options={[
          { value: "season", label: current ? "This season" : "Season" },
          { value: "games", label: "All games" },
          { value: "career", label: "Career and injuries" },
        ]}
      />
      </div>
      {view === "season" ? (
        <div className="player-view fill">
          {lastSeason ? <Seasons d={d} onSeason={onSeason} /> : <GameByGame games={d.games} teamId={teamId} startsKnown={startsKnown} />}
          {!current ? (
            <SeasonCard d={d} />
          ) : nextGame && teamId === mine.id ? (
            <NextGame playerId={d.player_id} gameId={nextGame.game_id} games={d.games} />
          ) : lastSeason ? (
            <Reports d={d} />
          ) : (
            // No next game to talk about: his earlier seasons say if this one was a good one.
            <Seasons d={d} onSeason={onSeason} brief />
          )}
        </div>
      ) : view === "games" ? (
        <div className="player-list fill">
          <PlayerGames games={d.games} teamId={teamId} startsKnown={startsKnown} />
        </div>
      ) : (
        <div className="player-view fill">
          <Seasons d={d} onSeason={onSeason} />
          <Reports d={d} />
        </div>
      )}
    </>
  );
}

// The headshot again behind the header, large, blurred, faded and slowly moving. Decorative, hidden when it fails.
// The CDN refuses the 1040x760 size to browsers (Access Denied), and the blur hides that 260x190 is small.
function HeroBackdrop({ id }: { id: string }) {
  const [failed, setFailed] = useState(false);
  return (
    <div className="hero-backdrop" aria-hidden="true">
      <div className="hero-glow" />
      {!failed && <img src={headshotUrl(id)} alt="" onError={() => setFailed(true)} />}
    </div>
  );
}
