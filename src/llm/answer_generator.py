"""
Main entry point for the World Cup RAG system.

Pipeline:

User Question
        ↓
Retriever
        ↓
Prompt Builder
        ↓
Local Llama (Ollama)
        ↓
Final Answer
"""

from src.retrieval.retriever import retrieve
from src.llm.prompt_builder import build_prompt
from src.llm.ollama_connector import generate_response


def print_sources(results: dict):
    """
    Display the retrieved chunks that were provided to the LLM.
    """

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    print("\n")
    print("=" * 80)
    print("RETRIEVED SOURCES")
    print("=" * 80)

    for i, (document, metadata, distance) in enumerate(
        zip(documents, metadatas, distances),
        start=1,
    ):

        print(f"\nRank {i}")
        print("-" * 80)

        print(f"Match: {metadata.get('match', 'Unknown')}")
        print(f"Year: {metadata.get('year', 'Unknown')}")
        print(f"Stage: {metadata.get('stage', 'Unknown')}")
        print(f"Section: {metadata.get('section', 'Unknown')}")
        print(f"Team A: {metadata.get('team_a', 'Unknown')}")
        print(f"Team B: {metadata.get('team_b', 'Unknown')}")

        print(f"\nSimilarity Distance: {distance:.4f}")

        confidence = max(0.0, (1.0 - distance)) * 100
        print(f"Approx. Retrieval Confidence: {confidence:.1f}%")

        preview = document.replace("\n", " ")

        if len(preview) > 250:
            preview = preview[:250] + "..."

        print("\nChunk Preview:")
        print(preview)

    print("\n")
    print("=" * 80)


def answer_question(question: str):
    """
    Complete RAG pipeline.
    """

    results = retrieve(question)

    prompt = build_prompt(question, results)

    answer = generate_response(prompt)

    return answer, results


def main():

    print("=" * 80)
    print("WORLD CUP RAG SYSTEM")
    print("=" * 80)

    while True:

        question = input(
            "\nAsk a World Cup tactical question ('exit' to quit): "
        )

        if question.lower() == "exit":
            break

        answer, results = answer_question(question)

        print("\n")
        print("=" * 80)
        print("ANSWER")
        print("=" * 80)
        print(answer)

        print_sources(results)


if __name__ == "__main__":
    main()