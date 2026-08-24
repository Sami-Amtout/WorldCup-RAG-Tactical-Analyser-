# Data Card

## Dataset summary

The repository contains structured records and derived tactical documents for the 64 matches of the 2018 FIFA World Cup. Records include match identity, score, formations, event-derived aggregate statistics, tactical summaries, and source provenance.

## Sources

The principal event source is StatsBomb Open Data. Individual match documents contain source URLs and describe which facts each source supports. FIFA Technical Study Group material is used as a high-level analytical framework where documented; it is not treated as the source for match-event counts.

## Transformations

1. Raw match records are validated and enriched.
2. `src/generators/generate_match.py` produces Markdown match documents.
3. `src/generators/generate_chunks.py` splits documents at level-two headings and attaches match metadata.
4. `src/embeddings/build_vector_database.py` embeds chunks and builds the local Chroma index.

Derived match documents and chunks are committed so transformations can be audited. The vector index is excluded because it is reproducible and platform-specific.

## Intended use

- Educational exploration of retrieval-augmented generation
- Evidence-grounded World Cup match and tactical analysis
- Retrieval, prompting, and hallucination-mitigation experiments

## Limitations

- Current populated coverage is limited to the 2018 tournament.
- Event aggregates cannot establish every tactical intention or off-ball movement.
- Source or transformation errors can propagate into retrieval and answers.
- Team and player performance data should not be used for high-stakes employment or scouting decisions without independent validation.

## Licensing and attribution

Users are responsible for complying with the terms of each upstream data source. Repository documentation links to upstream sources; inclusion here does not transfer ownership of third-party data.
