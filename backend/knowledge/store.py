"""A small, dependency-free TF-IDF retriever — the 'semantic memory' index.

Documents are split into paragraph chunks, each vectorised with TF-IDF, and
queried by cosine similarity. This keeps the demo key-free and offline; the
interface (`search(query, k) -> [(chunk, score)]`) is exactly what you'd keep if
you swapped the backend for a real vector database with embeddings.
"""
from __future__ import annotations

import math
import re

_STOPWORDS = set(
    "the a an of to and or in on for with is are be as at by from this that it its our "
    "your we you they i he she them his her their not no any all can may must should will "
    "would over under into out up down if then else when what which who whom how".split()
)


def _tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOPWORDS and len(w) > 1]


class KnowledgeStore:
    def __init__(self, documents: list[dict]) -> None:
        self.chunks: list[dict] = []
        for doc in documents:
            for i, para in enumerate(p.strip() for p in doc["text"].split("\n\n")):
                if not para:
                    continue
                self.chunks.append(
                    {
                        "id": f"{doc['id']}#{i}",
                        "doc_id": doc["id"],
                        "title": doc["title"],
                        "category": doc["category"],
                        "text": para,
                        "tokens": _tokenize(para),
                    }
                )
        self._build_index()

    def _build_index(self) -> None:
        n = len(self.chunks)
        df: dict[str, int] = {}
        for c in self.chunks:
            for term in set(c["tokens"]):
                df[term] = df.get(term, 0) + 1
        # Smoothed idf.
        self.idf = {t: math.log((1 + n) / (1 + d)) + 1.0 for t, d in df.items()}

        for c in self.chunks:
            tf: dict[str, int] = {}
            for term in c["tokens"]:
                tf[term] = tf.get(term, 0) + 1
            vec = {t: f * self.idf.get(t, 0.0) for t, f in tf.items()}
            c["vec"] = vec
            c["norm"] = math.sqrt(sum(v * v for v in vec.values())) or 1.0

    def _query_vec(self, query: str) -> tuple[dict[str, float], float]:
        tf: dict[str, int] = {}
        for term in _tokenize(query):
            tf[term] = tf.get(term, 0) + 1
        vec = {t: f * self.idf.get(t, 0.0) for t, f in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return vec, norm

    def search(self, query: str, k: int = 4, min_score: float = 0.04) -> list[tuple[dict, float]]:
        qvec, qnorm = self._query_vec(query)
        if not qvec:
            return []
        scored: list[tuple[dict, float]] = []
        for c in self.chunks:
            dot = sum(w * c["vec"].get(t, 0.0) for t, w in qvec.items())
            if dot <= 0:
                continue
            score = dot / (qnorm * c["norm"])
            if score >= min_score:
                scored.append((c, score))
        scored.sort(key=lambda x: -x[1])
        return scored[:k]
