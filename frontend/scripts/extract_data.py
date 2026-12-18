"""Extract the small real facts the prototype needs from data/csv/ into src/data/*.json.

Run from frontend/:  python3 scripts/extract_data.py
Standard library only. Reads data/csv/ (run data/unzip.sh first if it is missing).
"""

import csv
import json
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


def careers(ids, team_names):
    """Regular season totals per season and team, before 2025-26, for the players in players.json."""
    by_name = {t["name"]: tid for tid, t in team_names.items()}
    stats = ("points", "reboundsTotal", "assists", "fieldGoalsMade", "fieldGoalsAttempted",
             "threePointersMade", "threePointersAttempted", "plusMinusPoints")
    totals = defaultdict(lambda: [0] * (2 + len(stats)))
    for r in rows(EOIN / "PlayerStatistics.csv"):
        # Regular season game ids start with 2 (8 digits). That keeps the NBA Cup games that count for
        # the regular season and drops preseason (1), All-Star (3), playoffs (4), play-in (5) and the Cup final (6).
        gid = r["gameId"].lstrip("0")
        if r["personId"] not in ids or not (gid.startswith("2") and len(gid) == 8):
            continue
        date = (r["gameDateTimeEst"] or r["gameDate"])[:10]
        # A game counts when he got on the floor: minutes above 0, or "0.0" minutes and no DNP comment
        # (a few seconds at the end of a game). An empty minutes field is a DNP.
        appeared = num(r["numMinutes"]) > 0 or (r["numMinutes"] != "" and not r["comment"])
        if len(date) < 7 or not appeared:
            continue
        # The season is in the game id (2YY#####), not in the date: the 2019-20 season ended in October 2020.
        yy = int(gid[1:3])
        season = 1900 + yy if yy >= 46 else 2000 + yy
        if season >= 2025:
            continue  # the replay season itself comes from players.json
        team = r["playerteamId"] or by_name.get(r["playerteamName"], "")
        t = totals[(r["personId"], season, team)]
        t[0] += 1
        t[1] += num(r["numMinutes"])
        for i, k in enumerate(stats, 2):
            t[i] += num(r[k])
    out = defaultdict(list)
    for (pid, season, team), t in sorted(totals.items(), key=lambda kv: kv[0][:2]):
        # Compact rows: [season_start, team_id, games, minutes, points, rebounds, assists, fgm, fga, 3pm, 3pa, plus_minus]
        out[pid].append([season, team, t[0], round(t[1], 1)] + [int(x) for x in t[2:]])
    return dict(out)


def regular_season(game_id):
    """Return the season start of a regular season game id (2YY#####, NBA Cup games included), or None."""
    gid = game_id.lstrip("0")
    if not (gid.startswith("2") and len(gid) == 8):
        return None
    yy = int(gid[1:3])
    return 1900 + yy if yy >= 46 else 2000 + yy


def game_logs(ids, team_names):
    """Every regular season box score row before 2025-26 of the players in players.json, for the season picker.

    One list per player and season. Compact rows:
    [game_id, date, team_id, opponent_id, home, team_score, opponent_score, start, played, minutes, points,
     rebounds, assists]. played is 1 when he got on the floor (minutes, also 0.0, and no DNP comment).
    """
    by_name = {t["name"]: tid for tid, t in team_names.items()}
    scores = {}
    for r in rows(EOIN / "Games.csv"):
        if regular_season(r["gameId"]) is not None and regular_season(r["gameId"]) < 2025:
            scores[r["gameId"]] = (r["hometeamId"], r["awayteamId"], int(num(r["homeScore"])), int(num(r["awayScore"])))
    logs = defaultdict(lambda: defaultdict(list))
    for r in rows(EOIN / "PlayerStatistics.csv"):
        season = regular_season(r["gameId"])
        if r["personId"] not in ids or season is None or season >= 2025:
            continue
        team = r["playerteamId"] or by_name.get(r["playerteamName"], "")
        game = scores.get(r["gameId"])
        home = None
        if game and team in game[:2]:
            home = team == game[0]
        opponent = r["opponentteamId"] or (game and (game[1] if home else game[0])) or ""
        team_score = game[2 if home else 3] if game and home is not None else None
        opponent_score = game[3 if home else 2] if game and home is not None else None
        appeared = num(r["numMinutes"]) > 0 or (r["numMinutes"] != "" and not r["comment"])
        date = (r["gameDateTimeEst"] or r["gameDate"])[:10]
        logs[r["personId"]][season].append([
            r["gameId"], date, team, opponent, None if home is None else int(home), team_score, opponent_score,
            int(bool(r["startingPosition"])), int(appeared), round(num(r["numMinutes"]), 1),
            int(num(r["points"])), int(num(r["reboundsTotal"])), int(num(r["assists"])),
        ])
    return {pid: {season: sorted(games, key=lambda g: (g[1], g[0])) for season, games in seasons.items()}
            for pid, seasons in logs.items()}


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
    write("careers", careers(set(players), team_names))
    write("game_logs", game_logs(set(players), team_names))
    write("injuries", injuries(bos_games, demo["game_id"]))
    write("catalogue", {"sources": catalogue(), "injury_audit": injury_audit()})


if __name__ == "__main__":
    main()
