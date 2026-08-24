# System Card

## System description

WorldCup-RAG is a retrieval-augmented application rather than a newly trained predictive model. It combines:

- `BAAI/bge-large-en-v1.5` for normalized text embeddings
- ChromaDB for persistent vector retrieval
- `llama3.1:8b`, served locally by Ollama, for response generation

## Inputs and outputs

Input is a natural-language World Cup question. Output is a natural-language answer generated from retrieved match-document sections.

## Grounding safeguards

- Explicit year and stage terms are converted into Chroma metadata filters.
- Retrieved chunks above the configured distance threshold are rejected.
- Weak results are not forcibly inserted into the prompt.
- Match identity, stage, teams, and score are surfaced as authoritative metadata.
- The generator is instructed to report insufficient evidence rather than invent facts.

## Evaluation

The test suite includes regression tests for a previously observed failure in which France was incorrectly described as losing to Croatia in a 2018 semifinal. The guarded query is constrained to the actual 2018 final document before semantic ranking.

This test is a targeted regression check, not a comprehensive benchmark. A future evaluation set should cover entity resolution, stage aliases, temporal filters, retrieval recall, citation faithfulness, answer correctness, and abstention behavior.

## Limitations and risks

- Generative output can still be incorrect even when context is correct.
- The fixed distance threshold is not calibrated on a large evaluation set.
- Metadata extraction is rule-based and may miss unusual phrasings.
- Local model versions or quantizations can produce different answers.
- No claim is made that event-derived aggregates fully describe tactical intent.

## Recommended use

Inspect retrieved evidence when accuracy matters. Treat generated answers as analytical summaries, not authoritative historical records, and validate important claims against cited primary sources.
