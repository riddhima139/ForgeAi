"""
Embedding utility – wraps SentenceTransformers (default) or OpenAI embeddings.
Returns list of float vectors, one per input text.
"""
from __future__ import annotations

import logging
from typing import List, Optional

import numpy as np

import config

logger = logging.getLogger(__name__)


_st_model = None  # lazy singleton


class _FallbackEmbedder:
    """Offline fallback if SentenceTransformer model cannot be downloaded."""

    def encode(
        self,
        texts: List[str],
        convert_to_numpy: bool = True,
        normalize_embeddings: bool = True,
        **kwargs,
    ):
        import hashlib
        vectors = []
        for text in texts:
            vec = np.zeros(config.EMBED_DIM, dtype=np.float32)
            words = text.lower().split()
            for w in words:
                h = int(hashlib.md5(w.encode("utf-8")).hexdigest(), 16)
                idx = h % config.EMBED_DIM
                sign = 1.0 if (h // config.EMBED_DIM) % 2 == 0 else -1.0
                vec[idx] += sign
            norm = np.linalg.norm(vec)
            if norm > 0:
                vec /= norm
            else:
                vec[0] = 1.0
            vectors.append(vec)
        return np.array(vectors)


def _get_st_model():
    global _st_model
    if _st_model is None:
        import os
        if os.getenv("OFFLINE_MODE", "false").lower() == "true":
            _st_model = _FallbackEmbedder()
            return _st_model
        try:
            from sentence_transformers import SentenceTransformer
            try:
                _st_model = SentenceTransformer(config.EMBED_MODEL, local_files_only=True)
            except Exception:
                _st_model = SentenceTransformer(config.EMBED_MODEL)
        except Exception:
            _st_model = _FallbackEmbedder()
    return _st_model


def embed_texts(texts: List[str]) -> List[List[float]]:
    """
    Embed a list of strings.  Returns one float-list per input.
    Chooses the backend based on config.USE_OPENAI_EMBEDDINGS.
    """
    if not texts:
        return []

    if config.USE_OPENAI_EMBEDDINGS:
        return _embed_openai(texts)
    return _embed_st(texts)


def embed_text(text: str) -> List[float]:
    return embed_texts([text])[0]


def _embed_st(texts: List[str]) -> List[List[float]]:
    import gc
    model = _get_st_model()

    # If already using fallback embedder, just call it directly
    if isinstance(model, _FallbackEmbedder):
        return model.encode(texts, convert_to_numpy=True, normalize_embeddings=True).tolist()

    try:
        import torch
        torch.set_num_threads(1)
    except ImportError:
        torch = None  # type: ignore

    all_vecs: List[List[float]] = []
    # Embed ONE text at a time to minimise peak RAM on memory-constrained machines.
    # If a single encode call OOMs we immediately fall back to the hash embedder for
    # that text (and all remaining texts) rather than crashing the whole pipeline.
    fallback = _FallbackEmbedder()
    use_fallback = False

    for i, text in enumerate(texts):
        if use_fallback:
            vec = fallback.encode([text], convert_to_numpy=True, normalize_embeddings=True)
            all_vecs.append(vec[0].tolist())
            continue
        try:
            if torch is not None:
                with torch.no_grad():
                    vecs = model.encode(
                        [text],
                        batch_size=1,
                        convert_to_numpy=True,
                        normalize_embeddings=True,
                        show_progress_bar=False,
                    )
            else:
                vecs = model.encode(
                    [text],
                    batch_size=1,
                    convert_to_numpy=True,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
            all_vecs.append(vecs[0].tolist())
        except (RuntimeError, MemoryError, Exception) as exc:
            logger.warning(
                "embedder: OOM/error on text %d, switching to fallback: %s",
                i, exc,
            )
            use_fallback = True
            gc.collect()
            vec = fallback.encode([text], convert_to_numpy=True, normalize_embeddings=True)
            all_vecs.append(vec[0].tolist())
        finally:
            gc.collect()

    return all_vecs


def _embed_openai(texts: List[str]) -> List[List[float]]:
    from openai import OpenAI
    client = OpenAI(api_key=config.OPENAI_API_KEY)
    # OpenAI API accepts max 2048 items; chunk if necessary
    result: List[List[float]] = []
    batch_size = 512
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        response = client.embeddings.create(
            model=config.OPENAI_EMBED_MODEL,
            input=batch,
        )
        for item in sorted(response.data, key=lambda x: x.index):
            result.append(item.embedding)
    return result


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """Return cosine similarity between two vectors."""
    va = np.array(a, dtype=np.float32)
    vb = np.array(b, dtype=np.float32)
    denom = np.linalg.norm(va) * np.linalg.norm(vb)
    if denom == 0:
        return 0.0
    return float(np.dot(va, vb) / denom)
