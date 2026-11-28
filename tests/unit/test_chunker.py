"""Unit tests for the chunker module."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pytest
from vector_store.chunker import chunk_document, _split_text


class TestSplitText:
    def test_basic_split(self):
        text = "A" * 1200
        spans = _split_text(text, chunk_size=512, overlap=64)
        assert len(spans) >= 2
        for start, end in spans:
            assert end > start
            assert end - start <= 512 + 51  # allow ±50 snap tolerance

    def test_single_chunk_short_text(self):
        text = "Hello world. This is a short document."
        spans = _split_text(text, chunk_size=512, overlap=64)
        assert len(spans) == 1
        assert spans[0] == (0, len(text))

    def test_overlap_between_chunks(self):
        text = "X" * 2000
        spans = _split_text(text, chunk_size=512, overlap=64)
        # Each chunk starts 64 chars before the previous one ended
        for i in range(1, len(spans)):
            prev_end = spans[i - 1][1]
            curr_start = spans[i][0]
            assert curr_start < prev_end, "Overlap not maintained"


class TestChunkDocument:
    SAMPLE_TEXT = b"This is paragraph one.\n\nThis is paragraph two with more text.\n\nThird paragraph here."

    def test_txt_produces_chunks(self):
        chunks = chunk_document(self.SAMPLE_TEXT, "test.txt", "test", "sess01")
        assert len(chunks) >= 1
        assert all(c.text for c in chunks)

    def test_chunk_metadata(self):
        chunks = chunk_document(self.SAMPLE_TEXT, "sample.txt", "hr", "abc123")
        c = chunks[0]
        assert c.source_file == "sample.txt"
        assert c.domain == "hr"
        assert c.session_id == "abc123"
        assert c.chunk_id  # non-empty UUID

    def test_empty_document(self):
        chunks = chunk_document(b"", "empty.txt", "test", "sess99")
        assert chunks == []

    def test_long_document_has_multiple_chunks(self):
        long_text = b" ".join([b"word"] * 1000)
        chunks = chunk_document(long_text, "long.txt", "test", "sess01", chunk_size=200, overlap=20)
        assert len(chunks) > 1

    def test_chunk_indices_are_sequential(self):
        long_text = b"sentence number " + b"X. " * 500
        chunks = chunk_document(long_text, "seq.txt", "test", "sess01")
        indices = [c.chunk_index for c in chunks]
        assert indices == list(range(len(chunks)))
