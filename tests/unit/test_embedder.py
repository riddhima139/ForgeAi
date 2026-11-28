"""Unit tests for the embedder module."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pytest


class TestEmbedder:
    def test_embed_texts_returns_list_of_floats(self):
        from vector_store.embedder import embed_texts
        result = embed_texts(["Hello world"])
        assert isinstance(result, list)
        assert len(result) == 1
        assert isinstance(result[0], list)
        assert all(isinstance(v, float) for v in result[0])

    def test_embed_multiple_texts(self):
        from vector_store.embedder import embed_texts
        texts = ["First sentence.", "Second sentence.", "Third."]
        result = embed_texts(texts)
        assert len(result) == 3
        # All vectors should be same dimension
        dims = {len(v) for v in result}
        assert len(dims) == 1

    def test_embed_empty_list(self):
        from vector_store.embedder import embed_texts
        result = embed_texts([])
        assert result == []

    def test_embed_text_single(self):
        from vector_store.embedder import embed_text
        vec = embed_text("Hello")
        assert isinstance(vec, list)
        assert len(vec) > 0

    def test_cosine_similarity_identical(self):
        from vector_store.embedder import embed_text, cosine_similarity
        v = embed_text("Hello world")
        sim = cosine_similarity(v, v)
        assert abs(sim - 1.0) < 0.001

    def test_cosine_similarity_different(self):
        from vector_store.embedder import embed_text, cosine_similarity
        v1 = embed_text("The employee handbook describes leave policy.")
        v2 = embed_text("The captain may approve emergency purchases up to $2000.")
        sim = cosine_similarity(v1, v2)
        assert 0.0 <= sim <= 1.0
        # Semantically different → should not be near 1.0
        assert sim < 0.95

    def test_similar_texts_have_higher_cosine(self):
        from vector_store.embedder import embed_text, cosine_similarity
        v1 = embed_text("annual leave policy for employees")
        v2 = embed_text("yearly vacation entitlement for staff")
        v3 = embed_text("turbocharger bearing replacement procedure")
        sim_related = cosine_similarity(v1, v2)
        sim_unrelated = cosine_similarity(v1, v3)
        assert sim_related > sim_unrelated
