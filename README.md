# WorldCup-RAG | Football Tactical Analysis

**Sami Amtout · Computational Modeling & Data Analytics, Virginia Tech**

`Python` · `Sentence Transformers` · `BGE-large` · `ChromaDB` · `Ollama` · `pytest`

WorldCup-RAG is a local retrieval-augmented generation system for evidence-grounded FIFA World Cup tactical analysis. It converts structured match data into readable match documents, chunks and embeds them with `BAAI/bge-large-en-v1.5`, retrieves relevant evidence from ChromaDB, and asks a local Ollama model to answer only from that evidence.

The current knowledge base covers all 64 matches from the 2018 FIFA World Cup. It includes raw structured records, generated match documents, retrieval chunks, source provenance, and tests for the retrieval safeguards.

## Results at a glance

| Metric | Verified repository contents |
| --- | ---: |
| Tournament coverage | 2018 FIFA World Cup |
| Match documents | 64 |
| Metadata-enriched retrieval chunks | 704 |
| Unit and regression test functions | 8 |
| Raw match records passing the included validator | 64 / 64 |

These are corpus, validation and test-suite counts, not measured retrieval precision or generation accuracy. The current repository does not include a complete benchmark dataset or recorded benchmark results. To reproduce the corpus counts without downloading a model, run the following from the repository root:

```bash
python3 - <<'PY'
import json
from pathlib import Path

docs = list(Path("data/processed/match_documents/2018").rglob("*.md"))
files = list(Path("data/processed/chunks/2018").rglob("*.json"))
chunks = sum(len(json.loads(p.read_text(encoding="utf-8"))["chunks"])
             for p in files)
print(f"Match documents: {len(docs)}")
print(f"Retrieval chunks: {chunks}")
PY
```

## Project contributions

- Structured match records into readable Markdown and section-level JSON, preserving match identity, teams, tournament stage and source provenance.
- Implemented normalized BGE embedding retrieval backed by a persistent ChromaDB index, with explicit year and stage metadata constraints.
- Integrated local Llama 3.1 8B generation with prompts that reject weak evidence and surface match identity and score.
- Implemented targeted regression tests for chunk boundaries, metadata, stage ambiguity and insufficient evidence.

## Why this project exists

General-purpose language models can confidently invent match results or mix evidence from different fixtures. This project makes the evidence path inspectable and uses deterministic metadata constraints for facts explicitly named in a question, such as tournament year and competition stage.

For example, a question about France against Croatia in the **2018 final** is filtered to the 2018 final before semantic ranking. Weak retrievals are rejected instead of being forced into the prompt.

## Architecture

```text
Structured match JSON
        |
        v
Markdown match documents
        |
        v
Section-level JSON chunks
        |
        v
BGE embeddings -> ChromaDB
        |
user question -> metadata filter + semantic retrieval
        |
        v
grounded prompt -> Ollama (Llama 3.1 8B) -> answer
```

## Repository layout

```text
data/
  raw/                    Structured source records and templates
  processed/
    match_documents/      Human-readable generated documents
    chunks/               Section-level retrieval records
scripts/                  Dataset enrichment and validation tools
src/
  embeddings/             Chroma index builder
  generators/             Document and chunk generation
  llm/                    Prompt construction and Ollama integration
  retrieval/              Embedding search and metadata safeguards
tests/                    Unit and retrieval-regression tests
docs/                     Data methodology and research notes
.github/workflows/        Continuous integration
```

The local virtual environment and generated Chroma index are intentionally not committed. Both are machine-specific or reproducible artifacts—not source data—and are rebuilt using the instructions below.

## Requirements

- Python 3.9–3.12
- [Ollama](https://ollama.com/) running locally
- Enough disk space to download `BAAI/bge-large-en-v1.5` on first use

## Setup

```bash
git clone https://github.com/Sami-Amtout/WorldCup-RAG-Tactical-Analyser-.git
cd WorldCup-RAG-Tactical-Analyser-

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

ollama pull llama3.1:8b
```

## Rebuild the knowledge base

The processed documents and chunks are committed for auditability. To regenerate them and rebuild ChromaDB:

```bash
python -m src.generators.generate_match --year 2018
python -m src.generators.generate_chunks --year 2018
python -m src.embeddings.build_vector_database --rebuild
```

The final command downloads the BGE embedding model on first use and writes the generated index under `data/vector_db/`.

## Ask questions

Start Ollama in another terminal, then run:

```bash
ollama serve
```

```bash
source .venv/bin/activate
python -m src.llm.answer_generator
```

Example question (run locally; no generated answer is asserted):

```text
what tactics did france use in the final against croatia in the 2018 world cup
```

## Test and validate

For a quick local regression check of the chunking code, no model is needed:

```bash
python -m pytest tests/test_generate_chunks.py
```

After installing the development dependencies, run all tests and raw-record checks:

```bash
pytest
python scripts/validate_raw_matches.py --path data/raw/matches/2018
```

Tests cover document chunking, metadata construction, year/stage retrieval constraints, rejection of weak evidence, and authoritative match metadata in prompts.

## Data and model transparency

- Embedding model: `BAAI/bge-large-en-v1.5`
- Generator: `llama3.1:8b` through local Ollama
- Vector store: ChromaDB
- Primary event evidence: StatsBomb Open Data
- Additional analytical framework: FIFA Technical Study Group material

Each processed match document records its own source URLs and intended use. See [data methodology](docs/data-methodology.md), [data card](DATA_CARD.md) and [model card](MODEL_CARD.md) for scope, limitations, and responsible-use notes.

## Known limitations

- The knowledge base currently covers 2018; the empty 2022 and 2026 folders are placeholders.
- Event data supports observable actions, not unrecorded coaching intent or a complete tactical shape model.
- Retrieval metadata extraction currently recognizes explicit years and common stage names.
- Answers depend on the quality of source records, retrieval, and the local generator.
- This is an analytical/educational project, not an official FIFA, StatsBomb, or team product.

## Reproducibility policy

Source records, transformation code, processed documents, retrieval chunks, dependency versions, and tests are versioned. Downloaded models, virtual environments, experiment caches, and vector indexes are regenerated locally and excluded from Git.

## License

Copyright © 2026 Sami Amtout. All rights reserved. The repository is public for viewing and evaluation, but no permission is granted to copy, modify, distribute, sublicense, sell, or create derivative works. See [LICENSE](LICENSE).
