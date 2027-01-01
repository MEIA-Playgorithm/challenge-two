"""Test the goals of the coach on 1 game of each team: do other goals choose another plan, and what does it cost?

The backend, the ML service and the decisions service must run. The script only reads.
Usage: python scripts/study_goals.py reports/goals_new [http://localhost:8000]
"""

import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean
from urllib.request import Request, urlopen

GAME = 51  # the game after 51 played, as in the demo
# The judgments win against rest, win against young and rest against young.
COACHES = {"win first": (9, 9, 1), "rest first": (1 / 9, 1, 9), "young first": (1, 1 / 9, 1 / 9)}
STAT_PROFILES = ("scoring", "rebounding", "playmaking")
MEASURES = ("win", "key_minutes", "young_minutes")


def call(address: str, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode()
    with urlopen(Request(address, data=data, headers={"content-type": "application/json"}), timeout=180) as answer:
        return json.load(answer)


def study_team(base: str, team_id: str) -> dict:
    game = call(f"{base}/season/{team_id}/games")["games"][GAME]["game_id"]
    path = f"{base}/season/{team_id}/games/{game}"

    def stat_plan(profile: str) -> tuple[dict[str, int], float]:
        score = call(f"{path}/plan/win-chance", {"locks": {}, "profile": profile, "max_rotation": 10, "caps": {}})
        minutes = {item["player_id"]: item["minutes"] for item in score["result"]["plan"]["minutes"]}
        return minutes, score["win_probability"]

    usual, usual_chance = stat_plan("balanced")
    stats = {}
    for profile in STAT_PROFILES:
        minutes, chance = stat_plan(profile)
        moved = sum(abs(minutes.get(key, 0) - usual.get(key, 0)) for key in {*minutes, *usual}) / 2
        stats[profile] = {"minutes_moved": moved, "win_change": chance - usual_chance}

    goals = {}
    for coach, (win_rest, win_young, rest_young) in COACHES.items():
        pairs = [
            {"a": "win", "b": "rest", "value": win_rest},
            {"a": "win", "b": "young", "value": win_young},
            {"a": "rest", "b": "young", "value": rest_young},
        ]
        answer = call(f"{path}/goals", {"pairs": pairs})
        goals[coach] = {"plan": answer["plans"][0]["name"], **answer["plans"][0]["measures"]}
    return {
        "team_id": team_id,
        "game_id": game,
        "stats": stats,
        "goals": goals,
        "worst": answer["worst"],
        "best": answer["best"],
        "plans": len(answer["plans"]),
    }


def summary(teams: list[dict]) -> dict:
    return {
        "teams": len(teams),
        "teams where the goals change the plan": sum(
            len({goal["plan"] for goal in team["goals"].values()}) > 1 for team in teams
        ),
        "choices": {coach: dict(Counter(team["goals"][coach]["plan"] for team in teams)) for coach in COACHES},
        "change against win first": {
            coach: {key: mean(t["goals"][coach][key] - t["goals"]["win first"][key] for t in teams) for key in MEASURES}
            for coach in COACHES
        },
        "step from the worst to the best plan": {
            key: mean(abs(team["best"][key] - team["worst"][key]) for team in teams) for key in MEASURES
        },
        "stat profiles against balanced": {
            profile: {
                "minutes_moved": mean(team["stats"][profile]["minutes_moved"] for team in teams),
                "largest_win_change": max(abs(team["stats"][profile]["win_change"]) for team in teams),
            }
            for profile in STAT_PROFILES
        },
    }


def main() -> None:
    folder = Path(sys.argv[1])
    base = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000"
    folder.mkdir(parents=True)  # an old result stays
    team_ids = [str(number) for number in range(1610612737, 1610612767)]
    with ThreadPoolExecutor(2) as pool:
        teams = list(pool.map(lambda team_id: study_team(base, team_id), team_ids))
    result = {"summary": summary(teams), "teams": teams}
    (folder / "metrics.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=1))


if __name__ == "__main__":
    main()
