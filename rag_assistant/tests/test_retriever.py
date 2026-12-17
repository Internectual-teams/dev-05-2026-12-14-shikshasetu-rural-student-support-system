"""Unit tests for vector similarity metrics, top-k retrieval accuracy, and edge cases."""

import json
from pathlib import Path
import tempfile
import unittest

from rag_assistant.embedder import MockEmbedder, cosine_similarity
from rag_assistant.exceptions import EmbeddingError, RetrievalError, VectorStoreError
from rag_assistant.pipeline import run_ingestion_pipeline
from rag_assistant.retriever import CurriculumRetriever, euclidean_distance, search_curriculum


class TestVectorSimilarityAndRetrieval(unittest.TestCase):
    """Covers similarity math, domain retrieval accuracy, citations, and error edge cases."""

    def test_cosine_similarity_and_euclidean_distance_math(self) -> None:
        self.assertAlmostEqual(cosine_similarity([1.0, 0.0], [1.0, 0.0]), 1.0, places=6)
        self.assertAlmostEqual(cosine_similarity([1.0, 0.0], [0.0, 1.0]), 0.0, places=6)
        self.assertAlmostEqual(cosine_similarity([1.0, 0.0], [-1.0, 0.0]), -1.0, places=6)
        self.assertAlmostEqual(euclidean_distance([0.0, 0.0], [3.0, 4.0]), 5.0, places=6)

        with self.assertRaises(EmbeddingError):
            cosine_similarity([1.0, 2.0], [1.0])
        with self.assertRaises(EmbeddingError):
            euclidean_distance([1.0, 2.0], [1.0])
        with self.assertRaises(EmbeddingError):
            euclidean_distance([], [])

    def test_retrieval_accuracy_on_curriculum_documents(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            index_file = Path(tmp) / "curriculum_chunks.json"
            curriculum_dir = Path(__file__).resolve().parent.parent / "data" / "curriculum"
            run_ingestion_pipeline(
                curriculum_dir=curriculum_dir,
                output_path=index_file,
                chunk_size=350,
                chunk_overlap=60,
                embedding_dim=64,
            )

            retriever = CurriculumRetriever(index_path=index_file)

            attendance_hits = retriever.retrieve(
                "guardian home visit red alert consecutive absences dropout risk", top_k=3
            )
            self.assertEqual(len(attendance_hits), 3)
            self.assertEqual(attendance_hits[0].doc_id, "attendance_and_dropout_guidelines")
            self.assertGreaterEqual(attendance_hits[0].score, attendance_hits[1].score)
            self.assertGreaterEqual(attendance_hits[1].score, attendance_hits[2].score)

            numeracy_hits = retriever.retrieve(
                "counting sticks place value strips fraction tiles arithmetic kit", top_k=2
            )
            self.assertEqual(len(numeracy_hits), 2)
            self.assertEqual(numeracy_hits[0].doc_id, "fln_curriculum_guide")

            handbook_hits = retriever.retrieve(
                "Mata-Pita parent teacher circles solar study lamps CSV export Friday", top_k=2
            )
            self.assertEqual(handbook_hits[0].doc_id, "field_coordinator_handbook")

    def test_top_k_citations_and_euclidean_metric(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            index_file = Path(tmp) / "chunks.json"
            curriculum_dir = Path(__file__).resolve().parent.parent / "data" / "curriculum"
            run_ingestion_pipeline(curriculum_dir=curriculum_dir, output_path=index_file)

            results = search_curriculum(
                query="bilingual story cards phonics reading",
                index_path=index_file,
                top_k=2,
                metric="euclidean",
            )
            self.assertEqual(len(results), 2)
            self.assertEqual(results[0].rank, 1)
            self.assertEqual(results[1].rank, 2)
            self.assertGreater(results[0].score, 0.0)
            self.assertLessEqual(results[0].score, 1.0)

            citation = results[0].citation
            for key in ("chunk_id", "doc_id", "title", "source_path", "chunk_index", "start_char", "end_char"):
                self.assertIn(key, citation)
            self.assertEqual(results[0].to_dict()["chunk_id"], results[0].chunk_id)

            retriever = CurriculumRetriever(index_path=index_file)
            all_results = retriever.retrieve("rural education", top_k=500)
            self.assertEqual(len(all_results), len(retriever.records))

    def test_min_score_filtering_and_legacy_schema_support(self) -> None:
        embedder = MockEmbedder(dimension=16)
        vec_a = embedder.embed_text("attendance daily log morning")
        vec_b = embedder.embed_text("fraction tiles counting sticks")

        payload = {
            "dimension": 16,
            "embedding_model": "mock-test",
            "records": [
                {
                    "id": "doc_a::chunk_0000",
                    "doc_id": "doc_a",
                    "title": "Doc A",
                    "source_path": "doc_a.txt",
                    "chunk_index": 0,
                    "text": "attendance daily log morning",
                    "metadata": {"start_char": 0, "end_char": 28},
                    "embedding": vec_a,
                },
                {
                    "id": "doc_b::chunk_0000",
                    "doc_id": "doc_b",
                    "title": "Doc B",
                    "source_path": "doc_b.txt",
                    "chunk_index": 0,
                    "text": "fraction tiles counting sticks",
                    "metadata": {"start_char": 0, "end_char": 30},
                    "embedding": vec_b,
                },
            ],
        }

        with tempfile.TemporaryDirectory() as tmp:
            index_file = Path(tmp) / "legacy.json"
            index_file.write_text(json.dumps(payload), encoding="utf-8")

            retriever = CurriculumRetriever(index_path=index_file)
            filtered = retriever.retrieve("attendance daily log morning", top_k=5, min_score=0.9)
            self.assertEqual(len(filtered), 1)
            self.assertEqual(filtered[0].chunk_id, "doc_a::chunk_0000")
            self.assertEqual(filtered[0].content, "attendance daily log morning")
            self.assertAlmostEqual(filtered[0].score, 1.0, places=3)

    def test_edge_cases_empty_query_missing_index_and_invalid_params(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            missing_path = tmp_path / "missing_index.json"
            with self.assertRaises(VectorStoreError):
                CurriculumRetriever(index_path=missing_path)

            empty_records_path = tmp_path / "empty_records.json"
            empty_records_path.write_text(
                json.dumps({"dimension": 16, "records": []}), encoding="utf-8"
            )
            with self.assertRaises(RetrievalError):
                CurriculumRetriever(index_path=empty_records_path)

            bad_dim_path = tmp_path / "bad_dim.json"
            bad_dim_path.write_text(
                json.dumps(
                    {
                        "dimension": 16,
                        "records": [
                            {
                                "chunk_id": "c1",
                                "content": "sample text",
                                "embedding": [0.1, 0.2],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            bad_dim_retriever = CurriculumRetriever(index_path=bad_dim_path)
            with self.assertRaises(RetrievalError):
                bad_dim_retriever.retrieve("sample query")

            valid_path = tmp_path / "valid.json"
            curriculum_dir = Path(__file__).resolve().parent.parent / "data" / "curriculum"
            run_ingestion_pipeline(curriculum_dir=curriculum_dir, output_path=valid_path)
            retriever = CurriculumRetriever(index_path=valid_path)

            for bad_query in ("", "   \n\t ", None, 123):
                with self.assertRaises(RetrievalError):
                    retriever.retrieve(bad_query)  # type: ignore[arg-type]

            for bad_k in (0, -2, True):
                with self.assertRaises(RetrievalError):
                    retriever.retrieve("attendance", top_k=bad_k)  # type: ignore[arg-type]

            with self.assertRaises(RetrievalError):
                retriever.retrieve("attendance", metric="manhattan")

            with self.assertRaises(RetrievalError):
                CurriculumRetriever(index_path=valid_path, embedder=MockEmbedder(dimension=8))


if __name__ == "__main__":
    unittest.main()
