"""
Build the persistent ChromaDB vector database for the World Cup RAG project.

Pipeline:
    data/processed/chunks/2018/*.json
        -> load chunk objects
        -> generate BGE embeddings
        -> store IDs, text, metadata, and embeddings in ChromaDB
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import chromadb
from sentence_transformers import SentenceTransformer


# ---------------------------------------------------------------------
# Project configuration
# ---------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

CHUNKS_DIRECTORY = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "chunks"
    / "2018"
)

DATABASE_DIRECTORY = (
    PROJECT_ROOT
    / "data"
    / "vector_db"
    / "world_cup_knowledge_base"
)

COLLECTION_NAME = "world_cup_knowledge_base"
MODEL_NAME = "BAAI/bge-large-en-v1.5"

BATCH_SIZE = 16
EXPECTED_EMBEDDING_DIMENSION = 1024


# ---------------------------------------------------------------------
# Load the embedding model
# ---------------------------------------------------------------------

def load_embedding_model() -> SentenceTransformer:
    """
    Load the BGE embedding model.

    Sentence Transformers downloads the model if needed and otherwise
    loads the cached local copy.
    """
    print(f"Loading embedding model: {MODEL_NAME}")

    model = SentenceTransformer(MODEL_NAME)

    embedding_dimension = model.get_sentence_embedding_dimension()

    print("Embedding model loaded successfully.")
    print(f"Model embedding dimension: {embedding_dimension}")

    if embedding_dimension != EXPECTED_EMBEDDING_DIMENSION:
        raise ValueError(
            "Unexpected embedding dimension. "
            f"Expected {EXPECTED_EMBEDDING_DIMENSION}, "
            f"but model returned {embedding_dimension}."
        )

    return model


# ---------------------------------------------------------------------
# Find and read chunk files
# ---------------------------------------------------------------------

def find_chunk_files(directory: Path) -> List[Path]:
    """
    Recursively find all JSON chunk files in the supplied directory.
    """
    if not directory.exists():
        raise FileNotFoundError(
            f"Chunk directory does not exist: {directory}"
        )

    chunk_files = sorted(directory.rglob("*.json"))

    if not chunk_files:
        raise FileNotFoundError(
            f"No JSON chunk files were found under: {directory}"
        )

    return chunk_files


def extract_chunk_list(json_data: Any, source_file: Path) -> List[Dict[str, Any]]:
    """
    Support either of these file structures:

    1. A direct JSON list:
       [
           {"chunk_id": "...", "text": "...", "metadata": {...}}
       ]

    2. A JSON object containing a chunks list:
       {
           "chunks": [
               {"chunk_id": "...", "text": "...", "metadata": {...}}
           ]
       }
    """
    if isinstance(json_data, list):
        chunks = json_data

    elif isinstance(json_data, dict) and isinstance(
        json_data.get("chunks"), list
    ):
        chunks = json_data["chunks"]

    else:
        raise ValueError(
            f"{source_file} must contain either a JSON list "
            "or a JSON object with a 'chunks' list."
        )

    valid_objects = [
        chunk for chunk in chunks if isinstance(chunk, dict)
    ]

    if len(valid_objects) != len(chunks):
        raise ValueError(
            f"{source_file} contains one or more chunks "
            "that are not JSON objects."
        )

    return valid_objects


def load_chunk_file(path: Path) -> List[Dict[str, Any]]:
    """
    Load all chunk objects from one JSON file.
    """
    try:
        with path.open("r", encoding="utf-8") as file:
            json_data = json.load(file)

    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid JSON in {path}: {error}"
        ) from error

    return extract_chunk_list(json_data, path)


# ---------------------------------------------------------------------
# Metadata preparation
# ---------------------------------------------------------------------

def metadata_value_to_scalar(value: Any) -> Any:
    """
    Convert metadata values into Chroma-compatible scalar values.

    Chroma metadata should contain strings, integers, floats, or booleans.
    Lists and dictionaries are converted into JSON strings.
    """
    if isinstance(value, (str, int, float, bool)):
        return value

    if value is None:
        return None

    if isinstance(value, (list, dict)):
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
        )

    return str(value)


def flatten_metadata(
    metadata: Dict[str, Any],
    source_file: Path,
) -> Dict[str, Any]:
    """
    Convert metadata into a flat dictionary of scalar values.

    None values are omitted because they do not help filtering.
    """
    flattened: Dict[str, Any] = {}

    for key, value in metadata.items():
        scalar_value = metadata_value_to_scalar(value)

        if scalar_value is not None:
            flattened[str(key)] = scalar_value

    # Keep the source path for traceability and debugging.
    flattened["source_file"] = str(
        source_file.relative_to(PROJECT_ROOT)
    )

    flattened["embedding_model"] = MODEL_NAME
    flattened["dataset_year"] = 2018

    return flattened


# ---------------------------------------------------------------------
# Validate and collect chunks
# ---------------------------------------------------------------------

def get_chunk_id(chunk: Dict[str, Any]) -> str:
    """
    Retrieve a chunk ID.

    The preferred key is 'chunk_id'. The 'id' key is accepted as a
    fallback to make the loader slightly more flexible.
    """
    value = chunk.get("chunk_id", chunk.get("id", ""))

    if value is None:
        return ""

    return str(value).strip()


def get_chunk_text(chunk: Dict[str, Any]) -> str:
    """
    Retrieve chunk text.

    The preferred key is 'text'. The 'content' and 'document' keys are
    accepted as fallbacks.
    """
    value = chunk.get(
        "text",
        chunk.get(
            "content",
            chunk.get("document", ""),
        ),
    )

    if value is None:
        return ""

    return str(value).strip()


def collect_chunks(
    chunk_files: List[Path],
) -> Tuple[
    List[str],
    List[str],
    List[Dict[str, Any]],
    List[str],
]:
    """
    Load and validate all chunk objects.

    Returns:
        ids
        documents
        metadatas
        validation_errors
    """
    ids: List[str] = []
    documents: List[str] = []
    metadatas: List[Dict[str, Any]] = []
    validation_errors: List[str] = []

    seen_ids: Set[str] = set()

    for chunk_file in chunk_files:
        try:
            chunks = load_chunk_file(chunk_file)

        except (OSError, ValueError) as error:
            validation_errors.append(str(error))
            continue

        for chunk_number, chunk in enumerate(chunks, start=1):
            chunk_location = (
                f"{chunk_file.relative_to(PROJECT_ROOT)} "
                f"(chunk {chunk_number})"
            )

            chunk_id = get_chunk_id(chunk)
            text = get_chunk_text(chunk)
            metadata = chunk.get("metadata", {})

            if not chunk_id:
                validation_errors.append(
                    f"{chunk_location}: missing or empty chunk_id."
                )
                continue

            if not text:
                validation_errors.append(
                    f"{chunk_location}: missing or empty text."
                )
                continue

            if not isinstance(metadata, dict):
                validation_errors.append(
                    f"{chunk_location}: metadata must be a JSON object."
                )
                continue

            if chunk_id in seen_ids:
                validation_errors.append(
                    f"{chunk_location}: duplicate chunk ID '{chunk_id}'."
                )
                continue

            seen_ids.add(chunk_id)

            prepared_metadata = flatten_metadata(
                metadata=metadata,
                source_file=chunk_file,
            )

            # Preserve a top-level section field when the chunk generator
            # stores it outside the metadata object.
            section = chunk.get("section")

            if section and "section" not in prepared_metadata:
                prepared_metadata["section"] = str(section)

            ids.append(chunk_id)
            documents.append(text)
            metadatas.append(prepared_metadata)

    return ids, documents, metadatas, validation_errors


# ---------------------------------------------------------------------
# Generate embeddings
# ---------------------------------------------------------------------

def generate_embeddings(
    model: SentenceTransformer,
    documents: List[str],
) -> List[List[float]]:
    """
    Generate one normalized embedding for every chunk document.
    """
    if not documents:
        raise ValueError(
            "There are no valid documents to embed."
        )

    print()
    print(f"Generating embeddings for {len(documents)} chunks...")

    embedding_array = model.encode(
        documents,
        batch_size=BATCH_SIZE,
        normalize_embeddings=True,
        show_progress_bar=True,
        convert_to_numpy=True,
    )

    if embedding_array.ndim != 2:
        raise ValueError(
            "The embedding model did not return a two-dimensional array."
        )

    if embedding_array.shape[0] != len(documents):
        raise ValueError(
            "The number of generated embeddings does not match "
            "the number of input documents."
        )

    if embedding_array.shape[1] != EXPECTED_EMBEDDING_DIMENSION:
        raise ValueError(
            "Generated embeddings have the wrong dimension. "
            f"Expected {EXPECTED_EMBEDDING_DIMENSION}, "
            f"received {embedding_array.shape[1]}."
        )

    print("Embedding generation completed.")
    print(f"Embedding matrix shape: {embedding_array.shape}")

    # Chroma accepts standard Python lists.
    return embedding_array.tolist()


# ---------------------------------------------------------------------
# Connect to ChromaDB
# ---------------------------------------------------------------------

def connect_to_chromadb(
    rebuild: bool,
):
    """
    Connect to the local persistent ChromaDB database.

    When rebuild=True, delete the existing collection and create a
    clean collection using cosine distance.
    """
    DATABASE_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    client = chromadb.PersistentClient(
        path=str(DATABASE_DIRECTORY)
    )

    if rebuild:
        try:
            client.delete_collection(
                name=COLLECTION_NAME
            )
            print(
                f"Deleted existing collection: {COLLECTION_NAME}"
            )

        except Exception:
            # The collection may not exist yet.
            pass

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={
            "hnsw:space": "cosine",
            "description": (
                "World Cup match knowledge-base chunks "
                "embedded with BAAI/bge-large-en-v1.5"
            ),
            "embedding_model": MODEL_NAME,
        },
    )

    return client, collection


# ---------------------------------------------------------------------
# Store records in ChromaDB
# ---------------------------------------------------------------------

def upsert_in_batches(
    collection,
    ids: List[str],
    documents: List[str],
    metadatas: List[Dict[str, Any]],
    embeddings: List[List[float]],
    batch_size: int = 100,
) -> None:
    """
    Insert or update Chroma records in manageable batches.
    """
    total_records = len(ids)

    for start_index in range(0, total_records, batch_size):
        end_index = min(
            start_index + batch_size,
            total_records,
        )

        collection.upsert(
            ids=ids[start_index:end_index],
            documents=documents[start_index:end_index],
            metadatas=metadatas[start_index:end_index],
            embeddings=embeddings[start_index:end_index],
        )

        print(
            f"Stored records {start_index + 1}"
            f"–{end_index} of {total_records}"
        )


# ---------------------------------------------------------------------
# Main build process
# ---------------------------------------------------------------------

def build_vector_database(rebuild: bool) -> None:
    """
    Run the complete chunk-to-vector-database pipeline.
    """
    print("=" * 70)
    print("WORLD CUP KNOWLEDGE BASE — VECTOR DATABASE BUILD")
    print("=" * 70)

    print(f"Project root: {PROJECT_ROOT}")
    print(f"Chunk directory: {CHUNKS_DIRECTORY}")
    print(f"Database directory: {DATABASE_DIRECTORY}")
    print(f"Collection: {COLLECTION_NAME}")
    print(f"Embedding model: {MODEL_NAME}")
    print()

    chunk_files = find_chunk_files(CHUNKS_DIRECTORY)

    print(f"Chunk JSON files found: {len(chunk_files)}")

    (
        ids,
        documents,
        metadatas,
        validation_errors,
    ) = collect_chunks(chunk_files)

    print(f"Valid chunk objects loaded: {len(ids)}")
    print(f"Invalid or duplicate chunks: {len(validation_errors)}")

    if validation_errors:
        print()
        print("Validation errors:")

        for error in validation_errors:
            print(f"  - {error}")

        raise ValueError(
            "Vector database build stopped because one or more "
            "chunk validation errors were found."
        )

    if not ids:
        raise ValueError(
            "No valid chunks were loaded."
        )

    model = load_embedding_model()

    embeddings = generate_embeddings(
        model=model,
        documents=documents,
    )

    _, collection = connect_to_chromadb(
        rebuild=rebuild
    )

    print()
    print("Writing records to ChromaDB...")

    upsert_in_batches(
        collection=collection,
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings,
    )

    final_count = collection.count()

    print()
    print("=" * 70)
    print("BUILD SUMMARY")
    print("=" * 70)
    print(f"Chunk JSON files: {len(chunk_files)}")
    print(f"Valid chunks: {len(ids)}")
    print(f"Embedding dimension: {len(embeddings[0])}")
    print(f"ChromaDB records: {final_count}")
    print(f"Database path: {DATABASE_DIRECTORY}")

    if final_count != len(ids):
        raise RuntimeError(
            "The final ChromaDB count does not match the number "
            "of loaded chunks."
        )

    print()
    print("Vector database built successfully.")


def parse_arguments() -> argparse.Namespace:
    """
    Read command-line arguments.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Generate BGE embeddings from processed World Cup chunks "
            "and store them in a persistent ChromaDB collection."
        )
    )

    parser.add_argument(
        "--rebuild",
        action="store_true",
        help=(
            "Delete the existing Chroma collection before rebuilding it."
        ),
    )

    return parser.parse_args()


def main() -> None:
    args = parse_arguments()

    build_vector_database(
        rebuild=args.rebuild
    )


if __name__ == "__main__":
    main()