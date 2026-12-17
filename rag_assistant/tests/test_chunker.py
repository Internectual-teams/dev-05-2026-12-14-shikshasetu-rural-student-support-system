"""Unit tests for overlapping text chunking logic and edge cases."""

import unittest

from rag_assistant.chunker import chunk_text, normalize_text
from rag_assistant.exceptions import ChunkingError


class TestTextChunking(unittest.TestCase):
    """Covers normal overlapping chunking, word boundaries, and edge cases."""

    def test_overlapping_chunks_preserve_context_and_offsets(self) -> None:
        text = (
            "Field coordinators record student attendance daily before ten thirty. "
            "Students with five consecutive absences trigger a red alert warning. "
            "Coordinators conduct a guardian home visit within forty eight hours. "
            "Interventions include bridge worksheets and flexible batch schedules."
        )
        chunks = chunk_text(
            text=text,
            doc_id="attendance",
            source_path="attendance.md",
            chunk_size=110,
            chunk_overlap=30,
        )

        self.assertGreaterEqual(len(chunks), 3)
        for idx, chunk in enumerate(chunks):
            self.assertEqual(chunk.chunk_index, idx)
            self.assertEqual(chunk.chunk_id, f"attendance::chunk_{idx:04d}")
            self.assertEqual(chunk.doc_id, "attendance")
            self.assertEqual(chunk.source_path, "attendance.md")
            self.assertLessEqual(chunk.char_count, 110)
            self.assertEqual(chunk.char_count, len(chunk.text))
            self.assertEqual(chunk.word_count, len(chunk.text.split()))

        for prev_chunk, next_chunk in zip(chunks, chunks[1:]):
            self.assertGreater(prev_chunk.end_char, next_chunk.start_char)
            prev_words = set(prev_chunk.text.split())
            next_words = set(next_chunk.text.split())
            self.assertTrue(prev_words.intersection(next_words))

    def test_word_boundaries_are_not_split_when_whitespace_exists(self) -> None:
        words = [f"word{i:03d}" for i in range(40)]
        text = " ".join(words)
        chunks = chunk_text(text=text, doc_id="vocab", chunk_size=60, chunk_overlap=15)

        valid_words = set(words)
        for chunk in chunks:
            for token in chunk.text.split():
                self.assertIn(token, valid_words)

    def test_zero_overlap_produces_non_overlapping_chunks(self) -> None:
        text = " ".join(f"item{i}" for i in range(40))
        chunks = chunk_text(text=text, doc_id="zero", chunk_size=50, chunk_overlap=0)

        self.assertGreater(len(chunks), 1)
        for prev_chunk, next_chunk in zip(chunks, chunks[1:]):
            self.assertLessEqual(prev_chunk.end_char, next_chunk.start_char)

    def test_empty_and_whitespace_text_returns_empty_list(self) -> None:
        self.assertEqual(chunk_text(""), [])
        self.assertEqual(chunk_text("   \n\t\r\n  "), [])

    def test_short_text_returns_single_chunk(self) -> None:
        text = "Short rural education guideline."
        chunks = chunk_text(text=text, doc_id="short", chunk_size=200, chunk_overlap=20)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].text, text)
        self.assertEqual(chunks[0].start_char, 0)
        self.assertEqual(chunks[0].end_char, len(text))

    def test_unbroken_long_token_without_spaces_completes_safely(self) -> None:
        text = "x" * 250
        chunks = chunk_text(text=text, doc_id="unbroken", chunk_size=100, chunk_overlap=25)

        self.assertEqual(len(chunks), 3)
        self.assertEqual(chunks[0].text, "x" * 100)
        self.assertEqual(chunks[1].start_char, 75)
        self.assertEqual(chunks[1].end_char, 175)
        self.assertEqual(chunks[2].start_char, 150)
        self.assertEqual(chunks[2].end_char, 250)

    def test_normalize_text_cleans_crlf_and_excess_whitespace(self) -> None:
        raw = "  Line   one\r\n\r\n\r\nLine\t\ttwo   "
        self.assertEqual(normalize_text(raw), "Line one\n\nLine two")

    def test_invalid_inputs_raise_chunking_error(self) -> None:
        with self.assertRaises(ChunkingError):
            chunk_text(None)  # type: ignore[arg-type]
        with self.assertRaises(ChunkingError):
            chunk_text("valid text", chunk_size=0)
        with self.assertRaises(ChunkingError):
            chunk_text("valid text", chunk_size=-10)
        with self.assertRaises(ChunkingError):
            chunk_text("valid text", chunk_size=True)  # type: ignore[arg-type]
        with self.assertRaises(ChunkingError):
            chunk_text("valid text", chunk_size=50, chunk_overlap=-1)
        with self.assertRaises(ChunkingError):
            chunk_text("valid text", chunk_size=50, chunk_overlap=50)
        with self.assertRaises(ChunkingError):
            chunk_text("valid text", chunk_size=50, chunk_overlap=75)
        with self.assertRaises(ChunkingError):
            chunk_text("valid text", doc_id="   ")


if __name__ == "__main__":
    unittest.main()
