from pathlib import Path
import re
import chromadb
from sentence_transformers import SentenceTransformer

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATABASE_DIRECTORY = (
    PROJECT_ROOT
    / "data"
    /"vector_db"
    / "world_cup_knowledge_base"
)

COLLECTION_NAME = "world_cup_knowledge_base"

def connect_to_chromadb():
    """
    Open the existing persistent ChromaDB database and return the collection containing the World Cup embeddings.
    """

    client = chromadb.PersistentClient(
        path = str(DATABASE_DIRECTORY)
    )

    collection = client.get_collection(
        name = COLLECTION_NAME
    )

    return client, collection

MODEL_NAME = "BAAI/bge-large-en-v1.5"

STAGE_ALIASES = {
    "final": "final",
    "semi-final": "semifinal",
    "semi final": "semifinal",
    "semifinal": "semifinal",
    "quarter-final": "quarterfinal",
    "quarter final": "quarterfinal",
    "quarterfinal": "quarterfinal",
    "round of 16": "round_of_16",
    "third-place": "third_place",
    "third place": "third_place",
    "group stage": "group_stage",
}


def build_metadata_filter(question: str):
    """Extract high-confidence year and stage constraints from a question."""
    normalized = " ".join(question.lower().split())
    conditions = []

    year_match = re.search(r"\b(?:19|20)\d{2}\b", normalized)
    if year_match:
        # Chunks currently store the year as a string.
        conditions.append({"year": year_match.group(0)})

    # Check the more specific knockout-round names before plain "final".
    for phrase in sorted(STAGE_ALIASES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(phrase)}s?\b", normalized):
            conditions.append({"stage": STAGE_ALIASES[phrase]})
            break

    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}

def load_embedding_model():
    """
    Load the same embedding model that used to build the vector database.
    """
    return SentenceTransformer(MODEL_NAME)

# Retrieve function
def retrieve(question: str, k: int = 5):
    """
    Retrieve the k most relevant chunks from the vector database
    for a user's question.
    """

    # Connect to the existing ChromaDB collection
    _, collection = connect_to_chromadb()

    # Load the same embedding model used to build the database
    model = load_embedding_model()

    # Convert the user's question into an embedding
    query_embedding = model.encode(
        question,
        normalize_embeddings = True,
    )

    # Perform semantic search
    query_arguments = {
        "query_embeddings": [query_embedding],
        "n_results": k,
        "include": ["documents", "metadatas", "distances"],
    }

    metadata_filter = build_metadata_filter(question)
    if metadata_filter:
        query_arguments["where"] = metadata_filter

    results = collection.query(
        **query_arguments,
    )

    return results

def main():
    while True:
        question = input("\nAsk a question (or type 'exit'): ")

        if question.lower() == "exit":
            break

        results = retrieve(question)

        print("\nTop Retrieved Chunks")
        print("=" * 60)

        for i, document in enumerate(results["documents"][0], start=1):
            print(f"\nResult {i}")
            print("-" * 60)
            print(document)


if __name__ == "__main__":
    main()
