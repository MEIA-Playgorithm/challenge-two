"""Extract the small real facts the prototype needs from data/csv/ into src/data/*.json.

Run from frontend-next/:  python3 scripts/extract_data.py
Standard library only. Reads data/csv/ (run data/unzip.sh first if it is missing).
"""

import csv
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSV = ROOT / "data" / "csv"
EOIN = CSV / "kaggle_eoinamoore_historical_nba"
OUT = Path(__file__).resolve().parents[1] / "src" / "data"

BOS = "1610612738"
MIA = "1610612748"
DEMO_DATE = "2026-02-06"
SEASON_PREFIX = "225"  # regular season 2025-26 game ids

csv.field_size_limit(sys.maxsize)


def rows(path):
    with open(path, newline="", encoding="utf-8") as handle:
        yield from csv.DictReader(handle)


def num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def write(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.json"
    path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"{path.name}: {path.stat().st_size / 1024:.0f} KiB")


def teams(active_ids):
    """Current name of each team in the 2025-26 league (the history row founded last)."""
    best = {}
    for r in rows(EOIN / "TeamHistories.csv"):
        tid = r["teamId"]
        if tid in active_ids and (tid not in best or int(r["seasonFounded"]) >= best[tid][0]):
            best[tid] = (int(r["seasonFounded"]), {"city": r["teamCity"], "name": r["teamName"],
                                                    "abbr": r["teamAbbrev"].strip()})
    return {tid: value for tid, (_, value) in best.items()}


def games():
    """Boston games of 2025-26 with scores and overtime flag, from TeamStatistics."""
    out = []
    for r in rows(EOIN / "TeamStatistics.csv"):
        if r["teamId"] != BOS or not r["gameId"].startswith(SEASON_PREFIX):
            continue
        out.append({
            "game_id": r["gameId"],
            "date": r["gameDateTimeEst"][:10],
            "tip": r["gameDateTimeEst"][11:16],
            "home": r["home"] == "1",
            "opponent_id": r["opponentTeamId"],
            "team_score": int(num(r["teamScore"])),
            "opponent_score": int(num(r["opponentScore"])),
            "overtime": num(r["numMinutes"]) > 240,
        })
    out.sort(key=lambda g: g["date"])
    return out


def league_games():
    """Every 2025-26 regular season result as [game_id, date, home_id, away_id, home_score, away_score].
    The mock win model uses it for team margin ratings."""
    out = {}
    for r in rows(EOIN / "TeamStatistics.csv"):
        if not r["gameId"].startswith(SEASON_PREFIX) or r["home"] != "1":
            continue
        out[r["gameId"]] = [r["gameId"], r["gameDateTimeEst"][:10], r["teamId"], r["opponentTeamId"],
                            int(num(r["teamScore"])), int(num(r["opponentScore"]))]
    return sorted(out.values(), key=lambda g: g[1])


def players_meta(ids):
    meta = {}
    for r in rows(EOIN / "Players.csv"):
        if r["personId"] not in ids:
            continue
        pos = "".join(p for p, k in (("G", "guard"), ("F", "forward"), ("C", "center")) if r[k] == "1")
        meta[r["personId"]] = {
            "name": f"{r['firstName']} {r['lastName']}".strip(),
            "position": pos or None,
            "birth": r["birthDate"][:10] or None,
        }
    return meta


def player_logs(game_ids_bos, demo_game_id):
    """Every 2025-26 regular season row of anyone who played for BOS, or for MIA up to the demo game."""
    keep_teams = {BOS, MIA}
    by_person = defaultdict(list)
    tracked = set()
    for r in rows(EOIN / "PlayerStatistics.csv"):
        if not r["gameId"].startswith(SEASON_PREFIX):
            continue
        team = r["playerteamId"]
        by_person[r["personId"]].append({
            "game_id": r["gameId"],
            "date": r["gameDateTimeEst"][:10],
            "team_id": team,
            "start": bool(r["startingPosition"]),
            "minutes": round(num(r["numMinutes"]), 1),
            "points": int(num(r["points"])),
            "rebounds": int(num(r["reboundsTotal"])),
            "assists": int(num(r["assists"])),
        })
        if team == BOS or (team == MIA and r["gameDateTimeEst"][:10] <= DEMO_DATE):
            tracked.add(r["personId"])
    logs = {}
    for pid in tracked:
        games = sorted(by_person[pid], key=lambda g: g["date"])
        if not any(g["team_id"] == BOS for g in games):
            games = [g for g in games if g["date"] <= DEMO_DATE]  # Miami-only players: up to the demo game
        # Compact rows: [game_id, date, team_id, start, minutes, points, rebounds, assists]
        logs[pid] = [[g["game_id"], g["date"], g["team_id"], int(g["start"]), g["minutes"],
                      g["points"], g["rebounds"], g["assists"]] for g in games if g["team_id"]]
    return logs


def injuries(bos_games, demo_game_id):
    """Last official report before 00:00 US Eastern of game day: all BOS games, plus MIA for the demo game."""
    wanted = {g["game_id"]: g["date"] for g in bos_games}
    best = {}  # (game_id, team_id) -> (report_datetime, [rows])
    for r in rows(CSV / "sportsdataverse_injuries" / "injury_report_2026.csv"):
        gid = r["game_id"].lstrip("0")
        if gid not in wanted:
            continue
        team = r["team_id"]
        if team != BOS and not (team == MIA and gid == demo_game_id):
            continue
        stamp = r["report_datetime"][:19]
        if stamp >= wanted[gid] + "T00:00:00":
            continue
        key = (gid, team)
        cur = best.get(key)
        if cur is None or stamp > cur[0]:
            best[key] = (stamp, [])
            cur = best[key]
        if stamp == cur[0] and r["report_player_name"]:
            cur[1].append({
                "player_id": r["person_id"] or None,
                "name": r["report_player_name"],
                "status": r["current_status"],
                "reason": r["reason"],
            })
    out = defaultdict(dict)
    for (gid, team), (stamp, entries) in best.items():
        out[gid][team] = {"report_time": stamp, "players": entries}
    return out


def injury_audit():
    audit = []
    for path in sorted((CSV / "sportsdataverse_injuries").glob("injury_report_*.csv")):
        total = named = matched = 0
        report_games = set()
        for r in rows(path):
            total += 1
            if r["report_player_name"]:
                named += 1
                report_games.add(r["game_id"])
                if r["person_id"]:
                    matched += 1
        audit.append({"season": int(path.stem[-4:]), "rows": total, "player_rows": named,
                      "matched_ids": matched, "games_with_report": len(report_games)})
    return audit


def catalogue():
    sources = []
    for folder in sorted(p for p in CSV.iterdir() if p.is_dir()):
        files = []
        for path in sorted(folder.glob("*.csv")):
            with open(path, newline="", encoding="utf-8") as handle:
                header = next(csv.reader(handle), [])
            files.append({"path": f"{folder.name}/{path.name}", "size_bytes": path.stat().st_size,
                          "column_count": len(header), "columns": header[:60]})
        sources.append({"name": folder.name, "size_bytes": sum(f["size_bytes"] for f in files), "files": files})
    return sources


def clock_seconds(clock):
    # "PT11M44.00S" -> 704.0 seconds left in the period
    minutes, seconds = clock[2:-1].split("M")
    return round(int(minutes) * 60 + float(seconds), 1)


def play_by_play(bos_games):
    """Write src/data/pbp/<game_id>.json for every Boston game: the real play-by-play, compact.

    events: [period, seconds_left, kind, side (1 Boston, 0 opponent, -1 none), person_id, description,
    score_us, score_them, x, y, made (1, 0 or -1)]. x and y are the legacy half court coordinates of a
    shot in tenths of feet from the basket. periods: the players on court when each period starts.
    """
    wanted = {g["game_id"]: g for g in bos_games}
    game_id = re.compile(r",(" + SEASON_PREFIX + r"\d{5}),")
    by_game = {gid: [] for gid in wanted}
    with open(EOIN / "PlayByPlay.csv", encoding="utf-8", newline="") as f:
        header = next(csv.reader([f.readline()]))
        # cheap substring test first: the file is 5.8 GB and only about 45 000 lines are Boston games
        for row in csv.reader(line for line in f if (m := game_id.search(line)) and m.group(1) in wanted):
            r = dict(zip(header, row))
            if r["gameId"] in by_game:
                by_game[r["gameId"]].append(r)
    out_dir = OUT / "pbp"
    out_dir.mkdir(parents=True, exist_ok=True)
    for gid, rs in by_game.items():
        game = wanted[gid]
        rs.sort(key=lambda r: (int(r["period"]), int(r["orderNumber"])))
        names, events, starts = {}, [], {}
        for r in rs:
            side = 1 if r["teamTricode"] == "BOS" else 0 if r["teamTricode"] else -1
            pid = r["personId"] if r["playerFullName"] else ""
            if pid:
                names[pid] = r["playerFullName"]
            period = int(r["period"])
            kind = f"sub_{r['subType']}" if r["actionType"] == "substitution" else r["actionType"]
            # on court at the period start: seen in the period before any "in" substitution of his own
            if pid and side >= 0:
                seen = starts.setdefault((period, side), {})
                if pid not in seen:
                    seen[pid] = kind != "sub_in"
            home, away = int(num(r["scoreHome"]) or 0), int(num(r["scoreAway"]) or 0)
            us, them = (home, away) if game["home"] else (away, home)
            shot = r["isFieldGoal"] == "true" and r["xLegacy"] != ""
            made = 1 if r["shotResult"] == "Made" else 0 if r["shotResult"] == "Missed" else -1
            events.append([period, clock_seconds(r["clock"]), kind, side, pid, r["description"], us, them,
                           int(float(r["xLegacy"])) if shot else None, int(float(r["yLegacy"])) if shot else None, made])
        periods = sorted({e[0] for e in events})
        lineups = [{"period": p, "us": [i for i, on in starts.get((p, 1), {}).items() if on],
                    "them": [i for i, on in starts.get((p, 0), {}).items() if on]} for p in periods]
        (out_dir / f"{gid}.json").write_text(json.dumps({"game_id": gid, "names": names, "periods": lineups, "events": events},
                                                         separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print("play-by-play", len(by_game), "games")


def main():
    if not EOIN.exists():
        sys.exit("data/csv/ is missing. Run data/unzip.sh first.")
    league = league_games()
    team_names = teams({g[2] for g in league})
    bos_games = games()
    demo = next(g for g in bos_games if g["date"] == DEMO_DATE)
    print("demo game", demo)
    logs = player_logs({g["game_id"] for g in bos_games}, demo["game_id"])
    meta = players_meta(set(logs))
    players = {pid: {**meta.get(pid, {"name": pid, "position": None, "birth": None}), "games": g} for pid, g in logs.items()}
    write("league", league)
    write("season", {"season_start": 2025, "team_id": BOS, "demo_game_id": demo["game_id"],
                     "teams": team_names, "games": bos_games})
    write("players", players)
    write("injuries", injuries(bos_games, demo["game_id"]))
    write("catalogue", {"sources": catalogue(), "injury_audit": injury_audit()})
    play_by_play(bos_games)


if __name__ == "__main__":
    main()
