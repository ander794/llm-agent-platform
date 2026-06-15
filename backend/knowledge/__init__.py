"""Semantic memory / RAG: the firm's internal knowledge base + retrieval."""
from __future__ import annotations

from .corpus import DOCUMENTS
from .store import KnowledgeStore

store = KnowledgeStore(DOCUMENTS)

__all__ = ["store", "KnowledgeStore", "DOCUMENTS"]
