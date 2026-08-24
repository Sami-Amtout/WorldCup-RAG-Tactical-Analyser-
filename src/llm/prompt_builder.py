"""
Prompt builder for the World Cup RAG system.

This module converts retrieved ChromaDB results into a structured prompt
that is sent to the local Llama model.
"""

DISTANCE_THRESHOLD = 0.35


def build_prompt(question: str, results: dict) -> str:
    """
    Build a prompt for the LLM using only high-quality retrieved chunks.
    """

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    context = ""
    chunk_count = 0

    for document, metadata, distance in zip(
        documents,
        metadatas,
        distances,
    ):

        # Skip weak retrievals
        if distance > DISTANCE_THRESHOLD:
            continue

        chunk_count += 1

        context += f"""
============================================================
Retrieved Chunk {chunk_count}
============================================================

Similarity Distance:
{distance:.4f}

Match:
{metadata.get("document_id", metadata.get("match", "Unknown"))}

Year:
{metadata.get("year", "Unknown")}

Stage:
{metadata.get("stage", "Unknown")}

Section:
{metadata.get("section_heading", metadata.get("section", "Unknown"))}

Team A:
{metadata.get("team_a", "Unknown")}

Team B:
{metadata.get("team_b", "Unknown")}

Score (Team A-Team B):
{metadata.get("score", "Unknown")}

------------------------------------------------------------

{document}


"""

    # Never turn a weak retrieval into asserted evidence. The model receives an
    # empty context and is explicitly instructed to report insufficient data.
    if chunk_count == 0:
        context = "No retrieved chunk passed the relevance threshold."

    prompt = f"""
You are an expert football tactical analyst.

Your job is to answer questions ONLY from the supplied context.

Rules:

1. Never invent information.

2. Never use outside football knowledge.

3. If the context is insufficient, say:

"I could not find enough information in the World Cup knowledge base."

4. If multiple retrieved chunks contain useful information,
combine them into one coherent answer.

5. Explain tactical ideas clearly and naturally.

6. Prefer factual statements supported by the retrieved context.

7. Treat match metadata (year, stage, teams, and score) as authoritative.
Do not claim a winner or loser unless the supplied context establishes it.

============================================================
WORLD CUP KNOWLEDGE BASE
============================================================

{context}

============================================================
USER QUESTION
============================================================

{question}

============================================================
ANSWER
============================================================
"""

    return prompt
