from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]

TEMPLATE_PATH = PROJECT_ROOT / "data" / "raw" / "matches" / "TEMPLATE_MATCH.txt"
OUTPUT_ROOT = PROJECT_ROOT / "data" / "processed" / "match_documents"


REQUIRED_FIELDS = [
    "match_id",
    "year",
    "competition",
    "stage",
    "team_a",
    "team_b",
]


def slugify(value: Any) -> str:
    """
    Converts text into safe filenames.

    Example:
    "Brazil vs Croatia" -> "brazil-vs-croatia"
    """
    text = str(value).lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = text.strip("-")
    return text or "unknown"


def format_value(value: Any) -> str:
    """
    Converts Python values into clean Markdown text.
    """
    def label(key: Any) -> str:
        known_labels = {
            "average_shot_xg": "Average Shot xG",
            "counterattack_xg": "Counterattack xG",
            "match_id": "Match ID",
            "open_play_xg": "Open-Play xG",
            "pass_completion_pct": "Pass Completion %",
            "set_piece_xg": "Set-Piece xG",
            "statsbomb_xg": "StatsBomb xG",
            "url": "URL",
            "xg": "xG",
        }
        if str(key) in known_labels:
            return known_labels[str(key)]
        return str(key).replace("_", " ").strip().title()

    def format_scalar(item: Any) -> str:
        if item is None:
            return ""
        if isinstance(item, bool):
            return "true" if item else "false"
        return str(item).strip()

    def format_mapping(mapping: dict[Any, Any], indent: int = 0) -> list[str]:
        lines = []
        prefix = "  " * indent
        for key, item in mapping.items():
            if isinstance(item, dict):
                lines.append(f"{prefix}- {label(key)}:")
                lines.extend(format_mapping(item, indent + 1))
            elif isinstance(item, list):
                lines.append(f"{prefix}- {label(key)}:")
                for child in item:
                    if isinstance(child, dict):
                        lines.extend(format_mapping(child, indent + 1))
                    else:
                        lines.append(f"{'  ' * (indent + 1)}- {format_scalar(child)}")
            else:
                lines.append(f"{prefix}- {label(key)}: {format_scalar(item)}")
        return lines

    if value is None:
        return ""

    if isinstance(value, list):
        if not value:
            return ""

        lines = []
        for item in value:
            if isinstance(item, dict):
                item_lines = format_mapping(item)
                if lines:
                    lines.append("")
                lines.extend(item_lines)
            else:
                lines.append(f"- {item}")
        return "\n".join(lines)

    if isinstance(value, dict):
        return "\n".join(format_mapping(value))

    text = str(value).strip()
    return text


def load_json(path: Path) -> dict[str, Any]:
    """
    Loads one match JSON file.
    For Version 0, we only support one match per file.
    """
    if not path.exists():
        raise FileNotFoundError(f"Input file does not exist: {path}")

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict):
        raise ValueError("For Version 0, the input JSON must be one object, not a list.")

    return data


def validate_match_data(data: dict[str, Any]) -> None:
    """
    Makes sure the match has the minimum fields needed
    to create a useful document.
    """
    missing = []

    for field in REQUIRED_FIELDS:
        if field not in data or data[field] in [None, ""]:
            missing.append(field)

    if missing:
        missing_text = ", ".join(missing)
        raise ValueError(f"Missing required fields: {missing_text}")


def render_template(template_text: str, data: dict[str, Any]) -> str:
    """
    Replaces placeholders like {{team_a}} with actual values.
    """

    def replace_placeholder(match: re.Match) -> str:
        key = match.group(1).strip()

        if key not in data:
            return f"[[MISSING: {key}]]"

        return format_value(data[key])

    pattern = r"{{\s*([a-zA-Z0-9_]+)\s*}}"
    return re.sub(pattern, replace_placeholder, template_text)


def build_output_path(data: dict[str, Any]) -> Path:
    """
    Builds the output path for the generated match document.

    Example:
    data/processed/match_documents/2022/quarterfinal/brazil-vs-croatia-2022-qf.md
    """
    year = slugify(data.get("year", "unknown_year"))
    stage = slugify(data.get("stage", "unknown_stage"))
    team_a = slugify(data.get("team_a", "team_a"))
    team_b = slugify(data.get("team_b", "team_b"))
    match_id = slugify(data.get("match_id", "match"))

    output_dir = OUTPUT_ROOT / year / stage
    output_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{team_a}_vs_{team_b}_{match_id}.md"
    return output_dir / filename


def generate_match_document(input_path: Path) -> Path:
    """
    Main generator function:
    1. Load raw match JSON
    2. Validate required fields
    3. Load template
    4. Fill template
    5. Save Markdown document
    """
    data = load_json(input_path)
    validate_match_data(data)

    if not TEMPLATE_PATH.exists():
        raise FileNotFoundError(f"Template file not found: {TEMPLATE_PATH}")

    template_text = TEMPLATE_PATH.read_text(encoding="utf-8")
    document_text = render_template(template_text, data)

    output_path = build_output_path(data)
    output_path.write_text(document_text, encoding="utf-8")

    return output_path

def generate_match_documents_from_folder(input_dir: Path, recursive: bool = False) -> list[Path]:
    """
    Generates match documents for every .json file inside a folder.

    If recursive=True, it searches all subfolders too.
    Example:
    data/raw/matches/2022/
        group_stage/
        round_of_16/
        quarterfinal/
        semifinal/
        final/
    """
    if not input_dir.exists():
        raise FileNotFoundError(f"Input folder does not exist: {input_dir}")

    if not input_dir.is_dir():
        raise NotADirectoryError(f"Input path is not a folder: {input_dir}")

    if recursive:
        json_files = sorted(input_dir.rglob("*.json"))
    else:
        json_files = sorted(input_dir.glob("*.json"))

    if not json_files:
        print(f"No JSON files found in: {input_dir.relative_to(PROJECT_ROOT)}")
        return []

    output_paths = []

    for json_file in json_files:
        print(f"Processing: {json_file.relative_to(PROJECT_ROOT)}")

        try:
            output_path = generate_match_document(json_file)
            output_paths.append(output_path)
            print(f"  Generated: {output_path.relative_to(PROJECT_ROOT)}")
        except Exception as error:
            print(f"  Failed: {json_file.relative_to(PROJECT_ROOT)}")
            print(f"  Error: {error}")

    return output_paths


def generate_match_documents_from_year(year: int) -> list[Path]:
    """
    Generates match documents for every .json file inside one tournament year.

    Example:
    --year 2022

    Searches:
    data/raw/matches/2022/
    """
    year_dir = PROJECT_ROOT / "data" / "raw" / "matches" / str(year)

    if not year_dir.exists():
        raise FileNotFoundError(f"Year folder does not exist: {year_dir}")

    print(f"Generating match documents for year: {year}")
    print(f"Searching inside: {year_dir.relative_to(PROJECT_ROOT)}")
    print()

    return generate_match_documents_from_folder(year_dir, recursive=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate standardized RAG-ready match documents."
    )

    parser.add_argument(
        "--input",
        help="Path to one raw match JSON file.",
    )

    parser.add_argument(
        "--input-dir",
        help="Path to one folder of raw match JSON files.",
    )

    parser.add_argument(
        "--year",
        type=int,
        help="Generate match documents for every JSON file inside one tournament year folder.",
    )

    args = parser.parse_args()

    selected_modes = sum(
        option is not None
        for option in [args.input, args.input_dir, args.year]
    )

    if selected_modes == 0:
        parser.error("Use one of: --input, --input-dir, or --year.")

    if selected_modes > 1:
        parser.error("Use only one mode at a time: --input, --input-dir, or --year.")

    if args.input:
        input_path = PROJECT_ROOT / args.input
        output_path = generate_match_document(input_path)

        print("Generated match document:")
        print(output_path.relative_to(PROJECT_ROOT))

    elif args.input_dir:
        input_dir = PROJECT_ROOT / args.input_dir
        output_paths = generate_match_documents_from_folder(input_dir, recursive=False)

        print()
        print(f"Finished. Generated {len(output_paths)} match document(s).")

    elif args.year:
        output_paths = generate_match_documents_from_year(args.year)

        print()
        print(f"Finished. Generated {len(output_paths)} match document(s) for {args.year}.")


if __name__ == "__main__":
    main()
