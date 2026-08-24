from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "matches" / "2018" / "group_stage"
MATCHES_PATH = Path("/tmp/worldcup_2018_statsbomb_matches.json")
EVENTS_DIR = Path("/tmp/statsbomb_2018/events")
LINEUPS_DIR = Path("/tmp/statsbomb_2018/lineups")

STATSBOMB_REPO = "https://github.com/statsbomb/open-data"
FIFA_REPORT = (
    "https://digitalhub.fifa.com/m/649e84967b086928/original/"
    "evdvpfdkueqrdlbbrrus-pdf.pdf"
)

TEAM_ALIASES = {
    "IR Iran": "Iran",
    "South Korea": "South Korea",
}

ON_TARGET = {"Goal", "Saved", "Saved to Post"}
SET_PIECE_PATTERNS = {"From Corner", "From Free Kick", "From Throw In"}


def canonical_team(name: str) -> str:
    return TEAM_ALIASES.get(name, name)


def formation_text(value: int | str) -> str:
    digits = str(value)
    return "-".join(digits)


def team_events(events: list[dict[str, Any]], team: str) -> list[dict[str, Any]]:
    return [event for event in events if event.get("team", {}).get("name") == team]


def count_cards(events: list[dict[str, Any]], team: str) -> tuple[int, int]:
    yellow = 0
    red = 0
    for event in team_events(events, team):
        card = event.get("foul_committed", {}).get("card", {}).get("name")
        card = card or event.get("bad_behaviour", {}).get("card", {}).get("name")
        if card in {"Yellow Card", "Second Yellow"}:
            yellow += 1
        if card in {"Red Card", "Second Yellow"}:
            red += 1
    return yellow, red


def calculate_team_stats(events: list[dict[str, Any]], team: str) -> dict[str, Any]:
    selected = team_events(events, team)
    passes = [event for event in selected if event["type"]["name"] == "Pass"]
    shots = [event for event in selected if event["type"]["name"] == "Shot"]
    completed_passes = [event for event in passes if "outcome" not in event["pass"]]
    open_play_shots = [
        event for event in shots if event["shot"]["type"]["name"] == "Open Play"
    ]
    counterattack_shots = [
        event for event in shots if event["play_pattern"]["name"] == "From Counter"
    ]
    set_piece_shots = [
        event
        for event in shots
        if event["play_pattern"]["name"] in SET_PIECE_PATTERNS
    ]
    yellow, red = count_cards(events, team)

    return {
        "shots": len(shots),
        "shots_on_target": sum(
            event["shot"]["outcome"]["name"] in ON_TARGET for event in shots
        ),
        "xg": round(sum(event["shot"]["statsbomb_xg"] for event in shots), 2),
        "average_shot_xg": round(
            sum(event["shot"]["statsbomb_xg"] for event in shots) / len(shots), 3
        )
        if shots
        else 0.0,
        "open_play_shots": len(open_play_shots),
        "open_play_xg": round(
            sum(event["shot"]["statsbomb_xg"] for event in open_play_shots), 2
        ),
        "passes_attempted": len(passes),
        "passes_completed": len(completed_passes),
        "pass_completion_pct": round(100 * len(completed_passes) / len(passes), 1)
        if passes
        else 0.0,
        "crosses_attempted": sum(bool(event["pass"].get("cross")) for event in passes),
        "crosses_completed": sum(
            bool(event["pass"].get("cross")) and "outcome" not in event["pass"]
            for event in passes
        ),
        "long_passes_attempted": sum(event["pass"].get("length", 0) >= 30 for event in passes),
        "completed_final_third_entries": sum(
            "outcome" not in event["pass"]
            and event.get("location", [120])[0] < 80
            and event["pass"].get("end_location", [0])[0] >= 80
            for event in passes
        ),
        "corners": sum(event["pass"].get("type", {}).get("name") == "Corner" for event in passes),
        "counterattack_shots": len(counterattack_shots),
        "counterattack_xg": round(
            sum(event["shot"]["statsbomb_xg"] for event in counterattack_shots), 2
        ),
        "set_piece_shots": len(set_piece_shots),
        "set_piece_xg": round(
            sum(event["shot"]["statsbomb_xg"] for event in set_piece_shots), 2
        ),
        "pressures": sum(event["type"]["name"] == "Pressure" for event in selected),
        "counterpressures": sum(
            event["type"]["name"] == "Pressure" and bool(event.get("counterpress"))
            for event in selected
        ),
        "interceptions": sum(event["type"]["name"] == "Interception" for event in selected),
        "blocks": sum(event["type"]["name"] == "Block" for event in selected),
        "recoveries": sum(event["type"]["name"] == "Ball Recovery" for event in selected),
        "fouls_committed": sum(event["type"]["name"] == "Foul Committed" for event in selected),
        "yellow_cards": yellow,
        "red_cards": red,
    }


def goal_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    moments: list[dict[str, Any]] = []
    for event in events:
        event_type = event["type"]["name"]
        if event_type == "Shot" and event["shot"]["outcome"]["name"] == "Goal":
            shot = event["shot"]
            moment = {
                "minute": event["minute"],
                "second": event["second"],
                "event": "goal",
                "team": event["team"]["name"],
                "player": event["player"]["name"],
                "play_pattern": event["play_pattern"]["name"],
                "shot_type": shot["type"]["name"],
                "statsbomb_xg": round(shot["statsbomb_xg"], 3),
            }
            key_pass_id = shot.get("key_pass_id")
            if key_pass_id:
                assist = next(
                    (item for item in events if item["id"] == key_pass_id), None
                )
                if assist and assist.get("pass", {}).get("goal_assist"):
                    moment["assist"] = assist["player"]["name"]
            moments.append(moment)
        elif event_type == "Own Goal Against":
            moments.append(
                {
                    "minute": event["minute"],
                    "second": event["second"],
                    "event": "own_goal_against",
                    "team": event["team"]["name"],
                    "player": event["player"]["name"],
                }
            )
    return sorted(moments, key=lambda item: (item["minute"], item["second"]))


def dismissal_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    moments = []
    for event in events:
        card = event.get("foul_committed", {}).get("card", {}).get("name")
        card = card or event.get("bad_behaviour", {}).get("card", {}).get("name")
        if card in {"Red Card", "Second Yellow"}:
            moments.append(
                {
                    "minute": event["minute"],
                    "second": event["second"],
                    "event": "dismissal",
                    "team": event["team"]["name"],
                    "player": event.get("player", {}).get("name", ""),
                    "card": card,
                }
            )
    return moments


def high_value_non_goal_chances(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return each team's highest-xG non-goal chance."""
    best: dict[str, dict[str, Any]] = {}
    for event in events:
        if event["type"]["name"] != "Shot":
            continue
        shot = event["shot"]
        if shot["outcome"]["name"] == "Goal":
            continue
        team = event["team"]["name"]
        if team not in best or shot["statsbomb_xg"] > best[team]["statsbomb_xg"]:
            best[team] = {
                "minute": event["minute"],
                "second": event["second"],
                "event": "highest_xg_non_goal_chance",
                "team": team,
                "player": event["player"]["name"],
                "outcome": shot["outcome"]["name"],
                "play_pattern": event["play_pattern"]["name"],
                "statsbomb_xg": round(shot["statsbomb_xg"], 3),
            }
    return list(best.values())


def goal_pattern_summary(
    goals: list[dict[str, Any]], team: str, opponent: str
) -> str:
    patterns = Counter(
        (
            "Penalty"
            if goal.get("shot_type") == "Penalty"
            else goal.get("play_pattern", "Own Goal")
        )
        for goal in goals
        if goal.get("team") == team and goal["event"] == "goal"
    )
    own_goals_for_team = sum(
        goal["event"] == "own_goal_against" and goal.get("team") == opponent
        for goal in goals
    )
    if own_goals_for_team:
        patterns["Opponent own goal"] += own_goals_for_team
    if not patterns:
        return "no recorded goals"
    return ", ".join(f"{count} {name.lower()}" for name, count in sorted(patterns.items()))


def tactical_fields(
    team_a: str,
    team_b: str,
    formation_a: str,
    formation_b: str,
    stats_a: dict[str, Any],
    stats_b: dict[str, Any],
    goals: list[dict[str, Any]],
) -> dict[str, Any]:
    def in_possession(team: str, formation: str, stats: dict[str, Any]) -> str:
        return (
            f"Started in a {formation}. Completed {stats['passes_completed']} of "
            f"{stats['passes_attempted']} passes ({stats['pass_completion_pct']}%), "
            f"including {stats['completed_final_third_entries']} completed entries from "
            f"outside into the final third. The passing profile contained "
            f"{stats['long_passes_attempted']} attempts of at least 30 yards and "
            f"{stats['crosses_completed']} completed crosses from "
            f"{stats['crosses_attempted']} attempted. The attack produced "
            f"{stats['open_play_shots']} open-play shots ({stats['open_play_xg']:.2f} xG) "
            f"and {stats['shots']} shots overall ({stats['xg']:.2f} xG)."
        )

    def out_of_possession(stats: dict[str, Any], opponent: dict[str, Any]) -> str:
        return (
            f"StatsBomb recorded {stats['pressures']} pressures, {stats['interceptions']} "
            f"interceptions, {stats['blocks']} blocks and {stats['recoveries']} ball "
            f"recoveries, with {stats['fouls_committed']} fouls committed. The opponent "
            f"finished {opponent['completed_final_third_entries']} entries into the final "
            f"third and generated {opponent['shots']} shots ({opponent['xg']:.2f} xG)."
        )

    def transition(
        team: str, opponent_name: str, stats: dict[str, Any], opponent: dict[str, Any]
    ) -> str:
        return (
            f"{team} attacking transition: produced {stats['counterattack_shots']} "
            f"shot(s) and "
            f"{stats['counterattack_xg']:.2f} xG from possessions StatsBomb tagged "
            f"'From Counter'. {team} defensive transition: recorded "
            f"{stats['counterpressures']} pressure event(s) explicitly tagged "
            f"'counterpress' and allowed {opponent_name} "
            f"{opponent['counterattack_shots']} counterattack shot(s) "
            f"({opponent['counterattack_xg']:.2f} xG)."
        )

    def set_pieces(team: str, stats: dict[str, Any]) -> str:
        return (
            f"{team} took {stats['corners']} corner(s) and generated "
            f"{stats['set_piece_shots']} shot(s) from corner, free-kick or throw-in "
            f"play patterns, worth {stats['set_piece_xg']:.2f} xG."
        )

    if stats_a["xg"] > stats_b["xg"]:
        xg_edge = f"{team_a} had the higher StatsBomb xG ({stats_a['xg']:.2f}–{stats_b['xg']:.2f})"
    elif stats_b["xg"] > stats_a["xg"]:
        xg_edge = f"{team_b} had the higher StatsBomb xG ({stats_b['xg']:.2f}–{stats_a['xg']:.2f})"
    else:
        xg_edge = f"the teams had equal StatsBomb xG ({stats_a['xg']:.2f})"

    return {
        "one_line_tactical_answer": (
            f"From starting shapes of {formation_a} and {formation_b}, {team_a} created "
            f"{stats_a['shots']} shots ({stats_a['xg']:.2f} xG) to {team_b}'s "
            f"{stats_b['shots']} ({stats_b['xg']:.2f} xG), with counter/set-piece shot "
            f"splits of {stats_a['counterattack_shots']}/{stats_a['set_piece_shots']} "
            f"and {stats_b['counterattack_shots']}/{stats_b['set_piece_shots']}."
        ),
        "tactical_summary": (
            f"The StatsBomb event record shows that {xg_edge}; average shot values were "
            f"{stats_a['average_shot_xg']:.3f} for {team_a} and "
            f"{stats_b['average_shot_xg']:.3f} for {team_b}. Completed final-third "
            f"entries were {stats_a['completed_final_third_entries']}–"
            f"{stats_b['completed_final_third_entries']}, while explicitly tagged "
            f"counterpressures were {stats_a['counterpressures']}–"
            f"{stats_b['counterpressures']}. Goal origins were {team_a}: "
            f"{goal_pattern_summary(goals, team_a, team_b)}; {team_b}: "
            f"{goal_pattern_summary(goals, team_b, team_a)}. The description is limited "
            f"to event evidence; it does not infer untracked team shape or coaching intent."
        ),
        "team_a_in_possession": in_possession(team_a, formation_a, stats_a),
        "team_a_out_of_possession": out_of_possession(stats_a, stats_b),
        "team_a_transition": transition(team_a, team_b, stats_a, stats_b),
        "team_a_set_pieces": set_pieces(team_a, stats_a),
        "team_b_in_possession": in_possession(team_b, formation_b, stats_b),
        "team_b_out_of_possession": out_of_possession(stats_b, stats_a),
        "team_b_transition": transition(team_b, team_a, stats_b, stats_a),
        "team_b_set_pieces": set_pieces(team_b, stats_b),
        "tactical_patterns": [
            {
                "pattern": "shot_and_chance_profile",
                team_a: {"shots": stats_a["shots"], "xg": stats_a["xg"]},
                team_b: {"shots": stats_b["shots"], "xg": stats_b["xg"]},
            },
            {
                "pattern": "attacking_and_defensive_transition",
                team_a: {
                    "shots_from_counter": stats_a["counterattack_shots"],
                    "counterattack_xg": stats_a["counterattack_xg"],
                    "counterpressures": stats_a["counterpressures"],
                    "opponent_counter_shots_allowed": stats_b["counterattack_shots"],
                },
                team_b: {
                    "shots_from_counter": stats_b["counterattack_shots"],
                    "counterattack_xg": stats_b["counterattack_xg"],
                    "counterpressures": stats_b["counterpressures"],
                    "opponent_counter_shots_allowed": stats_a["counterattack_shots"],
                },
            },
            {
                "pattern": "set_piece_attack",
                team_a: {
                    "set_piece_shots": stats_a["set_piece_shots"],
                    "set_piece_xg": stats_a["set_piece_xg"],
                },
                team_b: {
                    "set_piece_shots": stats_b["set_piece_shots"],
                    "set_piece_xg": stats_b["set_piece_xg"],
                },
            },
            {
                "pattern": "territory_and_delivery",
                team_a: {
                    "completed_final_third_entries": stats_a["completed_final_third_entries"],
                    "crosses_attempted": stats_a["crosses_attempted"],
                    "long_passes_attempted": stats_a["long_passes_attempted"],
                },
                team_b: {
                    "completed_final_third_entries": stats_b["completed_final_third_entries"],
                    "crosses_attempted": stats_b["crosses_attempted"],
                    "long_passes_attempted": stats_b["long_passes_attempted"],
                },
            },
        ],
    }


def locate_raw_file(team_a: str, team_b: str, date: str) -> Path:
    matches = []
    for path in RAW_DIR.rglob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        raw_teams = {canonical_team(data["team_a"]), canonical_team(data["team_b"])}
        if raw_teams == {team_a, team_b} and data["date"] == date:
            matches.append(path)
    if len(matches) != 1:
        raise ValueError(f"Expected one raw file for {team_a} vs {team_b} on {date}: {matches}")
    return matches[0]


def main() -> None:
    match_index = json.loads(MATCHES_PATH.read_text(encoding="utf-8"))
    group_matches = [
        match
        for match in match_index
        if match["competition_stage"]["name"] == "Group Stage"
    ]
    if len(group_matches) != 48:
        raise ValueError(f"Expected 48 StatsBomb group matches, found {len(group_matches)}")

    changed = []
    for match in group_matches:
        match_id = match["match_id"]
        events_path = EVENTS_DIR / f"{match_id}.json"
        lineups_path = LINEUPS_DIR / f"{match_id}.json"
        if not events_path.exists() or not lineups_path.exists():
            raise FileNotFoundError(f"Missing StatsBomb source data for match {match_id}")

        events = json.loads(events_path.read_text(encoding="utf-8"))
        # Reading the lineup file verifies that the official match pair is complete.
        json.loads(lineups_path.read_text(encoding="utf-8"))

        home = match["home_team"]["home_team_name"]
        away = match["away_team"]["away_team_name"]
        raw_path = locate_raw_file(home, away, match["match_date"])
        data = json.loads(raw_path.read_text(encoding="utf-8"))

        starting_xi = {
            event["team"]["name"]: formation_text(event["tactics"]["formation"])
            for event in events
            if event["type"]["name"] == "Starting XI"
        }
        if set(starting_xi) != {home, away}:
            raise ValueError(f"Incomplete Starting XI formations for match {match_id}")

        display_a = data["team_a"]
        display_b = data["team_b"]
        raw_a = canonical_team(display_a)
        raw_b = canonical_team(display_b)
        stats_a = calculate_team_stats(events, raw_a)
        stats_b = calculate_team_stats(events, raw_b)
        goals = goal_events(events)
        for goal in goals:
            if goal.get("team") == raw_a:
                goal["team"] = display_a
            elif goal.get("team") == raw_b:
                goal["team"] = display_b
        moments = goals + dismissal_events(events) + high_value_non_goal_chances(events)
        for moment in moments:
            if moment.get("team") == raw_a:
                moment["team"] = display_a
            elif moment.get("team") == raw_b:
                moment["team"] = display_b
        moments.sort(key=lambda item: (item["minute"], item["second"]))

        expected_score = (
            f"{match['home_score']}-{match['away_score']}"
            if raw_a == home
            else f"{match['away_score']}-{match['home_score']}"
        )
        if data["score"] != expected_score:
            raise ValueError(
                f"Score mismatch in {raw_path}: {data['score']} vs {expected_score}"
            )
        if data["stage"] != "group_stage" or data["year"] != 2018:
            raise ValueError(f"Stage/year mismatch in {raw_path}")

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
            "Which goals, dismissals, counterattacks and set pieces shaped the match?",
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
                "used_for": "starting formations, event counts, xG, goals, cards and tactical evidence",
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
            "Tactical prose is restricted to patterns directly measurable in the cited event data.",
        ]

        raw_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        changed.append(raw_path)

    print(f"Updated {len(changed)} group-stage JSON files.")
    for path in sorted(changed):
        print(path.relative_to(PROJECT_ROOT))


if __name__ == "__main__":
    main()
