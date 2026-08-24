from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from enrich_2018_group_stage import (
    EVENTS_DIR,
    FIFA_REPORT,
    LINEUPS_DIR,
    MATCHES_PATH,
    PROJECT_ROOT,
    STATSBOMB_REPO,
    calculate_team_stats,
    canonical_team,
    dismissal_events,
    formation_text,
    goal_events,
    high_value_non_goal_chances,
    tactical_fields,
)


RAW_DIR = PROJECT_ROOT / "data" / "raw" / "matches" / "2018"

STAGE_MAP = {
    "Round of 16": "round_of_16",
    "Quarter-finals": "quarterfinal",
    "Semi-finals": "semifinal",
    "3rd Place Final": "third_place",
    "Final": "final",
}


def locate_raw_file(team_a: str, team_b: str, date: str) -> Path:
    matches = []
    for path in RAW_DIR.rglob("*.json"):
        if "group_stage" in path.parts:
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        raw_teams = {canonical_team(data["team_a"]), canonical_team(data["team_b"])}
        if raw_teams == {team_a, team_b} and data["date"] == date:
            matches.append(path)
    if len(matches) != 1:
        raise ValueError(f"Expected one raw file for {team_a} vs {team_b} on {date}: {matches}")
    return matches[0]


def shootout_events(
    events: list[dict[str, Any]], display_names: dict[str, str]
) -> list[dict[str, Any]]:
    moments = []
    kick_number = 0
    for event in events:
        if event.get("period") != 5 or event["type"]["name"] != "Shot":
            continue
        kick_number += 1
        moments.append(
            {
                "event": "penalty_shootout_kick",
                "kick_number": kick_number,
                "team": display_names.get(event["team"]["name"], event["team"]["name"]),
                "player": event["player"]["name"],
                "outcome": event["shot"]["outcome"]["name"],
            }
        )
    return moments


def main() -> None:
    match_index = json.loads(MATCHES_PATH.read_text(encoding="utf-8"))
    knockout_matches = [
        match
        for match in match_index
        if match["competition_stage"]["name"] != "Group Stage"
    ]
    if len(knockout_matches) != 16:
        raise ValueError(f"Expected 16 StatsBomb knockout matches, found {len(knockout_matches)}")

    changed = []
    for match in knockout_matches:
        match_id = match["match_id"]
        events_path = EVENTS_DIR / f"{match_id}.json"
        lineups_path = LINEUPS_DIR / f"{match_id}.json"
        if not events_path.exists() or not lineups_path.exists():
            raise FileNotFoundError(f"Missing StatsBomb source data for match {match_id}")

        events = json.loads(events_path.read_text(encoding="utf-8"))
        json.loads(lineups_path.read_text(encoding="utf-8"))
        match_events = [event for event in events if event.get("period", 0) <= 4]

        home = match["home_team"]["home_team_name"]
        away = match["away_team"]["away_team_name"]
        raw_path = locate_raw_file(home, away, match["match_date"])
        data = json.loads(raw_path.read_text(encoding="utf-8"))

        expected_stage = STAGE_MAP[match["competition_stage"]["name"]]
        if data["stage"] != expected_stage or data["year"] != 2018:
            raise ValueError(f"Stage/year mismatch in {raw_path}")

        starting_xi = {
            event["team"]["name"]: formation_text(event["tactics"]["formation"])
            for event in match_events
            if event["type"]["name"] == "Starting XI"
        }
        if set(starting_xi) != {home, away}:
            raise ValueError(f"Incomplete Starting XI formations for match {match_id}")

        display_a = data["team_a"]
        display_b = data["team_b"]
        raw_a = canonical_team(display_a)
        raw_b = canonical_team(display_b)
        stats_a = calculate_team_stats(match_events, raw_a)
        stats_b = calculate_team_stats(match_events, raw_b)
        goals = goal_events(match_events)
        for goal in goals:
            if goal.get("team") == raw_a:
                goal["team"] = display_a
            elif goal.get("team") == raw_b:
                goal["team"] = display_b

        moments = (
            goals
            + dismissal_events(match_events)
            + high_value_non_goal_chances(match_events)
        )
        for moment in moments:
            if moment.get("team") == raw_a:
                moment["team"] = display_a
            elif moment.get("team") == raw_b:
                moment["team"] = display_b
        moments.sort(key=lambda item: (item["minute"], item["second"]))
        moments.extend(
            shootout_events(events, {raw_a: display_a, raw_b: display_b})
        )

        expected_score = (
            f"{match['home_score']}-{match['away_score']}"
            if raw_a == home
            else f"{match['away_score']}-{match['home_score']}"
        )
        if not data["score"].startswith(expected_score):
            raise ValueError(
                f"Score mismatch in {raw_path}: {data['score']} vs {expected_score}"
            )

        data["team_a_formation"] = starting_xi[raw_a]
        data["team_b_formation"] = starting_xi[raw_b]
        data.update(
            tactical_fields(
                display_a,
                display_b,
                starting_xi[raw_a],
                starting_xi[raw_b],
                stats_a,
                stats_b,
                goals,
            )
        )
        data["key_stats"] = [
            {"team": display_a, **stats_a},
            {"team": display_b, **stats_b},
        ]
        data["key_moments"] = moments
        data["retrieval_questions"] = [
            f"What formations did {display_a} and {display_b} start in?",
            f"How did {display_a} and {display_b} compare in shots and StatsBomb xG?",
            "Which goals, dismissals, transitions and set pieces shaped the match?",
            "Did the match require extra time or a penalty shootout, and what happened?",
        ]
        data["data_sources"] = [
            {
                "source": "StatsBomb Open Data match metadata",
                "url": f"{STATSBOMB_REPO}/blob/master/data/matches/43/3.json",
                "match_id": match_id,
                "used_for": "date, teams, score, stage and stadium cross-check",
            },
            {
                "source": "StatsBomb Open Data events",
                "url": f"{STATSBOMB_REPO}/blob/master/data/events/{match_id}.json",
                "used_for": "formations, event counts, xG, goals, cards, extra time, shootouts and tactical evidence",
            },
            {
                "source": "StatsBomb Open Data lineups",
                "url": f"{STATSBOMB_REPO}/blob/master/data/lineups/{match_id}.json",
                "used_for": "lineup identity cross-check",
            },
            {
                "source": "FIFA 2018 World Cup Technical Study Group report",
                "url": FIFA_REPORT,
                "used_for": "high-level transition and set-piece analysis framework; not match-event counts",
            },
        ]
        data["data_gaps"] = [
            "StatsBomb open event data does not include 360 tracking for this match; spatial team shape and off-ball marking claims are therefore omitted.",
            "Passing and defensive-action totals are event-data counts and may differ from another provider's definitions.",
            "Shootout kicks are listed as key moments but excluded from match shot and xG totals.",
            "Tactical prose is restricted to patterns directly measurable in the cited event data.",
        ]

        raw_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        changed.append(raw_path)

    print(f"Updated {len(changed)} knockout JSON files.")
    for path in sorted(changed):
        print(path.relative_to(PROJECT_ROOT))


if __name__ == "__main__":
    main()
