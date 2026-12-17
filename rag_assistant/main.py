"""AAI-0002-W4-01: Entrypoint for chunking rural education guidelines into JSON vector storage."""

import argparse
from pathlib import Path
import sys
from typing import Sequence

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from rag_assistant.exceptions import RagPipelineError
from rag_assistant.pipeline import run_ingestion_pipeline
from rag_assistant.vector_store import load_vector_store


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    """Parse CLI arguments for the curriculum ingestion script."""
    pkg_dir = Path(__file__).resolve().parent
    repo_root = pkg_dir.parent
    parser = argparse.ArgumentParser(
        description="ShikshaSetu RAG Assistant: chunk curriculum guides and build a JSON vector store."
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=pkg_dir / "data" / "curriculum",
        help="Directory containing curriculum .txt or .md documents.",
    )
    parser.add_argument(
        "--output-file",
        type=Path,
        default=repo_root / "data" / "curriculum_chunks.json",
        help="Destination path for the generated JSON vector database.",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=350,
        help="Target maximum character length per text chunk.",
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=60,
        help="Character overlap between consecutive chunks.",
    )
    parser.add_argument(
        "--embedding-dim",
        type=int,
        default=64,
        help="Dimensionality of the generated mock embedding vectors.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] = ()) -> int:
    """Run the curriculum chunking and embedding generation pipeline."""
    args = parse_args(list(argv))

    try:
        result = run_ingestion_pipeline(
            curriculum_dir=args.input_dir,
            output_path=args.output_file,
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap,
            embedding_dim=args.embedding_dim,
        )
        store = load_vector_store(result.output_path)
    except RagPipelineError as exc:
        print(f"[ERROR] Pipeline failed: {exc}", file=sys.stderr)
        return 1

    print("ShikshaSetu RAG Ingestion Complete")
    print(f"- Documents processed : {result.documents_processed}")
    print(f"- Chunks created      : {result.chunks_created}")
    print(f"- Embedding dimension : {result.embedding_dimension}")
    print(f"- Vector store saved  : {result.output_path}")

    if store["records"]:
        first = store["records"][0]
        preview = first["content"][:100].replace("\n", " ")
        print(f"- Sample chunk ID     : {first['chunk_id']}")
        print(f"- Sample text preview : {preview}...")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
