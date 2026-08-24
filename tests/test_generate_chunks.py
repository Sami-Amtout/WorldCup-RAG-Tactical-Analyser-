from __future__ import annotations

import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = PROJECT_ROOT / "src" / "generators" / "generate_chunks.py"
SPEC = importlib.util.spec_from_file_location("generate_chunks", MODULE_PATH)
assert SPEC and SPEC.loader
generate_chunks = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(generate_chunks)


SAMPLE_DOCUMENT = """---
doc_type: "match_document"
match_id: "2018_test_alpha_vs_beta"
year: "2018"
competition: "FIFA World Cup"
stage: "group_stage"
date: "2018-06-01"
venue: "Test Stadium"
team_a: "Alpha"
team_b: "Beta"
score: "1-0"
teams: ["Alpha", "Beta"]
---

# Alpha vs Beta

## 1. Match Identity

- Score: 1-0

## 2. Tactical Profile

### 2.1 In Possession

Alpha circulated the ball.

### 2.2 Out of Possession

Beta defended.
"""


def test_parse_front_matter() -> None:
    metadata = generate_chunks.parse_front_matter(SAMPLE_DOCUMENT)

    assert metadata["match_id"] == "2018_test_alpha_vs_beta"
    assert metadata["year"] == "2018"
    assert metadata["teams"] == ["Alpha", "Beta"]


def test_split_sections_keeps_nested_headings_in_parent_chunk() -> None:
    sections = generate_chunks.split_markdown_sections(SAMPLE_DOCUMENT)

    assert len(sections) == 2
    assert sections[0]["section_heading"] == "1. Match Identity"
    assert sections[0]["text"].startswith("## 1. Match Identity")
    assert sections[1]["section_heading"] == "2. Tactical Profile"
    assert "### 2.1 In Possession" in sections[1]["text"]
    assert "### 2.2 Out of Possession" in sections[1]["text"]


def test_build_chunk_contains_document_and_section_metadata(tmp_path: Path) -> None:
    source_path = PROJECT_ROOT / "data" / "processed" / "match_documents" / "2018" / "test.md"
    metadata = generate_chunks.parse_front_matter(SAMPLE_DOCUMENT)
    section = generate_chunks.split_markdown_sections(SAMPLE_DOCUMENT)[0]

    chunk = generate_chunks.build_chunk(source_path, metadata, section)

    assert chunk["chunk_id"] == "2018-test-alpha-vs-beta__01__1-match-identity"
    assert chunk["metadata"]["document_id"] == "2018_test_alpha_vs_beta"
    assert chunk["metadata"]["section_number"] == "1"
    assert chunk["metadata"]["source_document"].endswith("/2018/test.md")
    assert chunk["text"].startswith("## 1. Match Identity")


def test_build_chunk_document_contains_all_sections() -> None:
    source_path = PROJECT_ROOT / "data" / "processed" / "match_documents" / "2018" / "test.md"
    metadata = generate_chunks.parse_front_matter(SAMPLE_DOCUMENT)
    sections = generate_chunks.split_markdown_sections(SAMPLE_DOCUMENT)

    document = generate_chunks.build_chunk_document(source_path, metadata, sections)

    assert document["document_id"] == "2018_test_alpha_vs_beta"
    assert document["chunk_count"] == 2
    assert len(document["chunks"]) == 2
    assert document["chunks"][0]["metadata"]["section_number"] == "1"
    assert document["chunks"][1]["metadata"]["section_number"] == "2"
    assert generate_chunks.output_path_for_document(
        Path("/tmp/chunks"),
        document,
    ).name == "2018-test-alpha-vs-beta.json"
