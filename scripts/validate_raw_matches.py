from __future__ import annotations
from pathlib import Path
import argparse
import json


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_MATCHES_DIR = PROJECT_ROOT / "data" / "raw" / "matches"


REQUIRED_FIELDS = [
    "match_id",
    "year",
    "competition",
    "stage",
    "date",
    "venue",
    "team_a",
    "team_b",
    "score",
    "team_a_formation",
    "team_b_formation",
    "one_line_tactical_answer",
    "tactical_summary",
    "team_a_in_possession",
    "team_a_out_of_possession",
    "team_a_transition",
    "team_a_set_pieces",
    "team_b_in_possession",
    "team_b_out_of_possession",
    "team_b_transition",
    "team_b_set_pieces",
    "key_stats",
    "key_moments",
    "tactical_patterns",
    "retrieval_questions",
    "data_sources",
    "data_gaps",
]


LIST_FIELDS = [
    "key_stats",
    "key_moments",
    "tactical_patterns",
    "retrieval_questions",
    "data_sources",
    "data_gaps",
]


ALLOWED_STAGES = {
    "group_stage",
    "round_of_32",
    "round_of_16",
    "quarterfinal",
    "semifinal",
    "third_place",
    "final",
}


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict):
        raise ValueError("JSON file must contain one object, not a list.")

    return data


def get_year_and_stage_from_path(path: Path) -> tuple[str | None, str | None]:
    """
    Expected path:
    data/raw/matches/2022/quarterfinal/brazil_croatia.json
    """
    try:
        relative = path.relative_to(RAW_MATCHES_DIR)
    except ValueError:
        return None, None

    parts = relative.parts

    if len(parts) < 3:
        return None, None

    year_folder = parts[0]
    stage_folder = parts[1]

    return year_folder, stage_folder


def validate_match_file(path: Path) -> list[str]:
    errors = []

    try:
        data = load_json(path)
    except Exception as error:
        return [f"Invalid JSON: {error}"]

    for field in REQUIRED_FIELDS:
        if field not in data:
            errors.append(f"Missing field: {field}")

    for field in LIST_FIELDS:
        if field in data and not isinstance(data[field], list):
            errors.append(f"Field should be a list: {field}")

    if "year" in data and not isinstance(data["year"], int):
        errors.append("Field should be an integer: year")

    year_folder, stage_folder = get_year_and_stage_from_path(path)

    if year_folder and "year" in data:
        if str(data["year"]) != year_folder:
            errors.append(
                f"Year mismatch: folder says {year_folder}, JSON says {data['year']}"
            )

    if stage_folder:
        if stage_folder not in ALLOWED_STAGES:
            errors.append(f"Unknown stage folder: {stage_folder}")

        if "stage" in data and data["stage"] != stage_folder:
            errors.append(
                f"Stage mismatch: folder says {stage_folder}, JSON says {data['stage']}"
            )

    if "team_a" in data and "team_b" in data:
        if data["team_a"] == data["team_b"]:
            errors.append("team_a and team_b cannot be the same")

    return errors


def find_match_json_files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]

    files = []

    for json_file in path.rglob("*.json"):
        # Skip template files like _RAW_MATCH_TEMPLATE.json
        if json_file.name.startswith("_"):
            continue

        files.append(json_file)

    return sorted(files)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate raw World Cup match JSON files."
    )

    parser.add_argument(
        "--path",
        default="data/raw/matches",
        help="File or folder to validate.",
    )

    args = parser.parse_args()

    target_path = PROJECT_ROOT / args.path

    if not target_path.exists():
        raise FileNotFoundError(f"Path does not exist: {target_path}")

    json_files = find_match_json_files(target_path)

    if not json_files:
        print("No match JSON files found.")
        return

    total_errors = 0

    print(f"Validating {len(json_files)} match file(s)...")
    print()

    for json_file in json_files:
        errors = validate_match_file(json_file)

        relative_path = json_file.relative_to(PROJECT_ROOT)

        if errors:
            print(f"FAILED: {relative_path}")
            for error in errors:
                print(f"  - {error}")
            print()
            total_errors += len(errors)
        else:
            print(f"OK: {relative_path}")

    print()

    if total_errors == 0:
        print("Validation passed. All raw match files look good.")
    else:
        print(f"Validation failed with {total_errors} error(s).")


if __name__ == "__main__":
    main()
