"""
ChromaDB client – manages collections and provides query/insert helpers.
Each agent gets an isolated collection: forgeai_{domain_slug}_{session_id}
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

import chromadb
from chromadb.config import Settings

import config
from vector_store.chunker import Chunk
from vector_store.embedder import embed_texts, embed_text


_chroma_client: Optional[chromadb.PersistentClient] = None


def _get_client() -> chromadb.PersistentClient:
    global _chroma_client
    if _chroma_client is None:
        config.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _chroma_client = chromadb.PersistentClient(
            path=str(config.CHROMA_DIR),
        )
    return _chroma_client


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9_]", "_", text.lower())[:30]


def collection_name(domain: str, session_id: str) -> str:
    return f"forgeai_{_slug(domain)}_{session_id}"


def get_or_create_collection(name: str) -> chromadb.Collection:
    client = _get_client()
    return client.get_or_create_collection(
        name=name,
        metadata={"hnsw:space": "cosine"},
    )


def delete_collection(name: str) -> None:
    client = _get_client()
    try:
        client.delete_collection(name)
    except Exception:
        pass


_EMBED_BATCH_SIZE = 4  # keep RAM usage low; embedder further embeds 1-at-a-time internally


def add_chunks(col_name: str, chunks: List[Chunk]) -> None:
    """Embed and add chunks to the named collection in small batches to avoid OOM."""
    if not chunks:
        return
    collection = get_or_create_collection(col_name)

    for batch_start in range(0, len(chunks), _EMBED_BATCH_SIZE):
        batch = chunks[batch_start : batch_start + _EMBED_BATCH_SIZE]
        texts = [c.text for c in batch]
        embeddings = embed_texts(texts)

        collection.add(
            ids=[c.chunk_id for c in batch],
            embeddings=embeddings,
            documents=texts,
            metadatas=[
                {
                    "source_file": c.source_file,
                    "page_number": c.page_number,
                    "section_heading": c.section_heading,
                    "char_start": c.char_start,
                    "char_end": c.char_end,
                    "chunk_index": c.chunk_index,
                    "domain": c.domain,
                    "session_id": c.session_id,
                }
                for c in batch
            ],
        )


def query(
    col_name: str,
    query_text: str,
    top_k: int = config.DEFAULT_TOP_K,
    score_threshold: float = config.DEFAULT_SCORE_THRESHOLD,
) -> List[Dict[str, Any]]:
    """
    Retrieve top-k chunks most similar to query_text.
    Returns list of dicts with keys: text, score, metadata.
    """
    collection = get_or_create_collection(col_name)
    q_embedding = embed_text(query_text)

    results = collection.query(
        query_embeddings=[q_embedding],
        n_results=min(top_k, collection.count() or 1),
        include=["documents", "metadatas", "distances"],
    )

    chunks: List[Dict[str, Any]] = []
    if not results["documents"] or not results["documents"][0]:
        return chunks

    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        # ChromaDB cosine distance = 1 - similarity
        score = 1.0 - dist
        if score >= score_threshold:
            chunks.append({"text": doc, "score": round(score, 4), "metadata": meta})

    # Sort by score descending
    chunks.sort(key=lambda x: x["score"], reverse=True)
    return chunks


def collection_count(col_name: str) -> int:
    collection = get_or_create_collection(col_name)
    return collection.count()
