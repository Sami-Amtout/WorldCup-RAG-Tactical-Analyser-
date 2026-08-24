from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MATCH_DOCUMENTS_ROOT = PROJECT_ROOT / "data" / "processed" / "match_documents"
CHUNKS_ROOT = PROJECT_ROOT / "data" / "processed" / "chunks"

SECTION_HEADING_PATTERN = re.compile(r"^## (?!#)(.+)$", re.MULTILINE)


def slugify(value: Any) -> str:
    text = str(value).lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-") or "unknown"


def parse_front_matter(markdown_text: str) -> dict[str, Any]:
    """
    Parse the simple YAML front matter emitted by generate_match.py.

    The generated match documents use scalar key/value pairs plus one JSON-style
    list for teams, so the standard library is sufficient here.
    """
    lines = markdown_text.splitlines()

    if not lines or lines[0].strip() != "---":
        raise ValueError("Markdown document does not start with front matter.")

    try:
        closing_index = lines.index("---", 1)
    except ValueError as error:
        raise ValueError("Markdown front matter is missing its closing delimiter.") from error

    metadata: dict[str, Any] = {}

    for line in lines[1:closing_index]:
        if not line.strip():
            continue

        if ":" not in line:
            raise ValueError(f"Invalid front matter line: {line}")

        key, raw_value = line.split(":", 1)
        key = key.strip()
        raw_value = raw_value.strip()

        if not key:
            raise ValueError(f"Front matter contains an empty key: {line}")

        try:
            value = json.loads(raw_value)
        except json.JSONDecodeError:
            value = raw_value

        metadata[key] = value

    return metadata


def split_markdown_sections(markdown_text: str) -> list[dict[str, Any]]:
    """
    Split a Markdown document at every level-two heading.

    Each returned chunk includes its `##` heading and all content beneath it,
    including nested `###` headings, up to the next `##` heading or end of file.
    """
    matches = list(SECTION_HEADING_PATTERN.finditer(markdown_text))
    sections = []

    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(markdown_text)
        text = markdown_text[start:end].strip()
        heading = match.group(1).strip()

        number_match = re.match(r"^(\d+(?:\.\d+)*)\.\s*", heading)
        section_number = number_match.group(1) if number_match else None

        sections.append(
            {
                "section_index": index,
                "section_number": section_number,
                "section_heading": heading,
                "text": text,
            }
        )

    return sections


def build_chunk(
    source_path: Path,
    document_metadata: dict[str, Any],
    section: dict[str, Any],
) -> dict[str, Any]:
    relative_source = source_path.relative_to(PROJECT_ROOT).as_posix()
    document_id = str(document_metadata.get("match_id") or source_path.stem)
    section_index = int(section["section_index"])
    section_heading = str(section["section_heading"])
    chunk_id = (
        f"{slugify(document_id)}"
        f"__{section_index + 1:02d}"
        f"__{slugify(section_heading)}"
    )

    return {
        "chunk_id": chunk_id,
        "text": section["text"],
        "metadata": {
            "document_id": document_id,
            "doc_type": document_metadata.get("doc_type", "match_document"),
            "year": document_metadata.get("year"),
            "competition": document_metadata.get("competition"),
            "stage": document_metadata.get("stage"),
            "date": document_metadata.get("date"),
            "venue": document_metadata.get("venue"),
            "team_a": document_metadata.get("team_a"),
            "team_b": document_metadata.get("team_b"),
            "teams": document_metadata.get("teams", []),
            "score": document_metadata.get("score"),
            "source_document": relative_source,
            "section_index": section_index,
            "section_number": section["section_number"],
            "section_heading": section_heading,
        },
    }


def build_chunk_document(
    source_path: Path,
    document_metadata: dict[str, Any],
    sections: list[dict[str, Any]],
) -> dict[str, Any]:
    chunks = [
        build_chunk(source_path, document_metadata, section)
        for section in sections
    ]
    document_id = str(document_metadata.get("match_id") or source_path.stem)

    return {
        "document_id": document_id,
        "chunk_count": len(chunks),
        "metadata": {
            "doc_type": document_metadata.get("doc_type", "match_document"),
            "year": document_metadata.get("year"),
            "competition": document_metadata.get("competition"),
            "stage": document_metadata.get("stage"),
            "date": document_metadata.get("date"),
            "venue": document_metadata.get("venue"),
            "team_a": document_metadata.get("team_a"),
            "team_b": document_metadata.get("team_b"),
            "teams": document_metadata.get("teams", []),
            "score": document_metadata.get("score"),
            "source_document": source_path.relative_to(PROJECT_ROOT).as_posix(),
        },
        "chunks": chunks,
    }


def output_path_for_document(
    output_dir: Path,
    chunk_document: dict[str, Any],
) -> Path:
    return output_dir / f"{slugify(chunk_document['document_id'])}.json"


def generate_chunks_for_document(source_path: Path, output_dir: Path) -> Path:
    markdown_text = source_path.read_text(encoding="utf-8")
    document_metadata = parse_front_matter(markdown_text)
    sections = split_markdown_sections(markdown_text)

    if not sections:
        raise ValueError(f"No level-two Markdown headings found in: {source_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    chunk_document = build_chunk_document(
        source_path,
        document_metadata,
        sections,
    )
    output_path = output_path_for_document(output_dir, chunk_document)
    output_path.write_text(
        json.dumps(chunk_document, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    return output_path


def generate_chunks_for_year(year: int) -> list[Path]:
    input_dir = MATCH_DOCUMENTS_ROOT / str(year)
    output_dir = CHUNKS_ROOT / str(year)

    if not input_dir.exists():
        raise FileNotFoundError(f"Match-document year folder does not exist: {input_dir}")

    markdown_files = sorted(input_dir.rglob("*.md"))

    if not markdown_files:
        raise FileNotFoundError(f"No Markdown match documents found in: {input_dir}")

    output_paths = []
    total_chunks = 0

    print(f"Generating chunks for year: {year}")
    print(f"Reading Markdown from: {input_dir.relative_to(PROJECT_ROOT)}")
    print(f"Writing JSON chunks to: {output_dir.relative_to(PROJECT_ROOT)}")
    print()

    for source_path in markdown_files:
        relative_source = source_path.relative_to(PROJECT_ROOT)
        try:
            output_path = generate_chunks_for_document(source_path, output_dir)
        except Exception as error:
            raise RuntimeError(f"Failed to chunk {relative_source}: {error}") from error

        chunk_count = len(split_markdown_sections(source_path.read_text(encoding="utf-8")))
        total_chunks += chunk_count
        output_paths.append(output_path)
        print(
            f"Generated 1 document with {chunk_count:2d} chunk(s): "
            f"{relative_source}"
        )

    print()
    print(
        f"Finished. Generated {len(output_paths)} JSON document(s) "
        f"containing {total_chunks} chunk(s)."
    )

    return output_paths


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Split processed Markdown match documents into section JSON chunks."
    )
    parser.add_argument(
        "--year",
        type=int,
        required=True,
        help="Chunk every Markdown match document for one World Cup year.",
    )
    args = parser.parse_args()

    generate_chunks_for_year(args.year)


if __name__ == "__main__":
    main()
