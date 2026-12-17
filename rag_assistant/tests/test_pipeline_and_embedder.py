"""Unit tests for document loading, mock embeddings, vector store JSON, and CLI."""

import json
import math
from pathlib import Path
import tempfile
import unittest

from rag_assistant import main as cli_main
from rag_assistant.embedder import MockEmbedder, cosine_similarity
from rag_assistant.exceptions import DocumentLoadError, EmbeddingError, VectorStoreError
from rag_assistant.loader import load_curriculum_documents, load_document
from rag_assistant.pipeline import run_ingestion_pipeline
from rag_assistant.vector_store import load_vector_store


class TestEmbedderAndPipeline(unittest.TestCase):
    """Covers mock embedding behavior, loader validation, and JSON vector database output."""

    def test_mock_embedder_is_deterministic_and_unit_normalized(self) -> None:
        embedder = MockEmbedder(dimension=32)
        text = "Attendance below 65 percent triggers a red alert home visit."

        vec_one = embedder.embed_text(text)
        vec_two = embedder.embed_text(text)

        self.assertEqual(len(vec_one), 32)
        self.assertEqual(vec_one, vec_two)
        norm = math.sqrt(sum(v * v for v in vec_one))
        self.assertAlmostEqual(norm, 1.0, places=4)

    def test_similar_texts_score_higher_than_unrelated_texts(self) -> None:
        embedder = MockEmbedder(dimension=64)
        base = embedder.embed_text("student attendance dropout risk red alert home visit")
        related = embedder.embed_text("guardian home visit for high dropout risk and attendance alert")
        unrelated = embedder.embed_text("counting sticks fraction tiles slate boards arithmetic kit")

        self.assertGreater(cosine_similarity(base, related), cosine_similarity(base, unrelated))

    def test_embedder_handles_symbol_only_and_invalid_inputs(self) -> None:
        embedder = MockEmbedder(dimension=16)
        symbol_vec = embedder.embed_text("--- *** !!!")
        self.assertEqual(len(symbol_vec), 16)
        self.assertAlmostEqual(math.sqrt(sum(v * v for v in symbol_vec)), 1.0, places=4)

        with self.assertRaises(EmbeddingError):
            MockEmbedder(dimension=0)
        with self.assertRaises(EmbeddingError):
            MockEmbedder(dimension=True)  # type: ignore[arg-type]
        with self.assertRaises(EmbeddingError):
            embedder.embed_text("")
        with self.assertRaises(EmbeddingError):
            embedder.embed_text("   \n  ")
        with self.assertRaises(EmbeddingError):
            embedder.embed_text(123)  # type: ignore[arg-type]

    def test_loader_error_handling_for_missing_empty_and_binary_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            with self.assertRaises(DocumentLoadError):
                load_curriculum_documents(tmp_path / "does_not_exist")

            empty_dir = tmp_path / "empty_dir"
            empty_dir.mkdir()
            with self.assertRaises(DocumentLoadError):
                load_curriculum_documents(empty_dir)

            empty_file = tmp_path / "blank.txt"
            empty_file.write_text("   \n", encoding="utf-8")
            with self.assertRaises(DocumentLoadError):
                load_document(empty_file)

            binary_file = tmp_path / "bad.txt"
            binary_file.write_bytes(b"\xff\xfe\x00\x80")
            with self.assertRaises(DocumentLoadError):
                load_document(binary_file)

    def test_end_to_end_pipeline_creates_valid_json_vector_store(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            docs_dir = tmp_path / "curriculum"
            docs_dir.mkdir()
            (docs_dir / "guide_one.md").write_text(
                "# Literacy Guide\n\n" + "Bilingual story cards support early reading fluency. " * 10,
                encoding="utf-8",
            )
            (docs_dir / "guide_two.txt").write_text(
                "Attendance Policy\n" + "Coordinators log attendance daily before 10:30 AM. " * 10,
                encoding="utf-8",
            )

            output_file = tmp_path / "out" / "curriculum_chunks.json"
            result = run_ingestion_pipeline(
                curriculum_dir=docs_dir,
                output_path=output_file,
                chunk_size=140,
                chunk_overlap=30,
                embedding_dim=48,
            )

            self.assertEqual(result.documents_processed, 2)
            self.assertGreaterEqual(result.chunks_created, 4)
            self.assertEqual(result.embedding_dimension, 48)
            self.assertTrue(output_file.exists())

            loaded = load_vector_store(output_file)
            self.assertEqual(loaded["total_documents"], 2)
            self.assertEqual(loaded["total_chunks"], result.chunks_created)
            self.assertEqual(loaded["dimension"], 48)
            self.assertEqual(len(loaded["records"]), result.chunks_created)

            first_record = loaded["records"][0]
            self.assertIn("chunk_id", first_record)
            self.assertIn("content", first_record)
            self.assertIn("metadata", first_record)
            self.assertEqual(len(first_record["embedding"]), 48)

            raw_json = output_file.read_text(encoding="utf-8")
            parsed = json.loads(raw_json)
            self.assertEqual(parsed["schema_version"], "1.0")

    def test_vector_store_load_errors_and_cli_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with self.assertRaises(VectorStoreError):
                load_vector_store(tmp_path / "missing.json")

            bad_json = tmp_path / "bad.json"
            bad_json.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(VectorStoreError):
                load_vector_store(bad_json)

            exit_fail = cli_main.main(["--input-dir", str(tmp_path / "missing_dir")])
            self.assertEqual(exit_fail, 1)

            exit_ok = cli_main.main(["--output-file", str(tmp_path / "cli_store.json")])
            self.assertEqual(exit_ok, 0)
            self.assertTrue((tmp_path / "cli_store.json").exists())


if __name__ == "__main__":
    unittest.main()
