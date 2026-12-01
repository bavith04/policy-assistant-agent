"""Hybrid search: BM25 (keywords) + ChromaDB (meaning), merged with Reciprocal Rank Fusion."""
import re
from collections import defaultdict
from typing import Optional

from rank_bm25 import BM25Okapi

from app.config import CHROMA_DIR, EMBED_MODEL, OPENAI_API_KEY, TOP_K, USE_LLM
from app.schemas import Chunk

STOPWORDS = set(
    "a an the is are was were be to of in on for and or what how many much do does can i my me we our "
    "you your it its this that with at by from into as per if when which who why where any there their "
    "have has will should am policy policies company employee employees get".split()
)


def stem(word: str) -> str:
    """Very light stemming so 'passwords'/'password' and 'reported'/'report' match."""
    for suffix in ("ing", "ed", "ly", "s"):
        if len(word) > 4 and word.endswith(suffix) and not word.endswith("ss"):
            word = word[: -len(suffix)]
            break
    return word.rstrip("e") if len(word) > 4 else word


def tokenize(text: str) -> list[str]:
    return [stem(t) for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


def rrf(rankings: list[list[str]], k: int = 60) -> list[str]:
    """Reciprocal Rank Fusion: items ranked high in several lists rise to the top."""
    scores = defaultdict(float)
    for ranking in rankings:
        for rank, item in enumerate(ranking):
            scores[item] += 1 / (k + rank + 1)
    return sorted(scores, key=scores.get, reverse=True)


class HybridRetriever:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = {c.id: c for c in chunks}
        self.ids = [c.id for c in chunks]
        self.bm25 = BM25Okapi([tokenize(c.text) for c in chunks]) if chunks else None
        self.collection = self._build_vector_index(chunks) if USE_LLM and chunks else None

    @property
    def departments(self) -> list[str]:
        return sorted({c.department for c in self.chunks.values()})

    def _build_vector_index(self, chunks: list[Chunk]):
        import chromadb
        from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction

        client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        try:
            client.delete_collection("policies")  # rebuild so the index matches the PDFs on disk
        except Exception:
            pass
        embed = OpenAIEmbeddingFunction(api_key=OPENAI_API_KEY, model_name=EMBED_MODEL)
        collection = client.create_collection("policies", embedding_function=embed, metadata={"hnsw:space": "cosine"})
        collection.add(
            ids=[c.id for c in chunks],
            documents=[c.text for c in chunks],
            metadatas=[c.model_dump(exclude={"id", "text"}) for c in chunks],
        )
        return collection

    def bm25_search(self, query: str, k: int = TOP_K, department: Optional[str] = None) -> list[tuple[str, float]]:
        if not self.bm25:
            return []
        scores = self.bm25.get_scores(tokenize(query))
        ranked = sorted(zip(self.ids, scores), key=lambda x: x[1], reverse=True)
        ranked = [(i, s) for i, s in ranked if s > 0 and (not department or self.chunks[i].department == department)]
        return ranked[:k]

    def vector_search(self, query: str, k: int = TOP_K, department: Optional[str] = None) -> list[str]:
        if not self.collection:
            return []
        where = {"department": department} if department else None
        result = self.collection.query(query_texts=[query], n_results=k, where=where)
        return result["ids"][0]

    def search(self, query: str, k: int = TOP_K, department: Optional[str] = None) -> list[str]:
        keyword = [i for i, _ in self.bm25_search(query, k, department)]
        semantic = self.vector_search(query, k, department)
        return rrf([keyword, semantic])[:k]

    def fused_search(self, queries: list[str], k: int = TOP_K, department: Optional[str] = None) -> list[Chunk]:
        """RAG-Fusion: run every query variant, then fuse all rankings into one list."""
        ranked = rrf([self.search(q, k, department) for q in queries])
        return [self.chunks[i] for i in ranked[:k]]
