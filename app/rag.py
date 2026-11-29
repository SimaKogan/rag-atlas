from functools import lru_cache

from .chunking import chunk_text
from .config import Settings, get_settings
from .providers import REFUSAL, get_provider
from .store import get_store


class RAG:
    def __init__(self, settings: Settings, provider, store):
        self.s, self.provider, self.store = settings, provider, store

    def ingest(self, doc_id: str, text: str) -> int:
        chunks = chunk_text(text, self.s.chunk_words, self.s.chunk_overlap)
        if chunks:
            self.store.add(doc_id, chunks, self.provider.embed(chunks))
        return len(chunks)

    def ask(self, question: str) -> dict:
        qvec = self.provider.embed([question], query=True)[0]
        hits = [h for h in self.store.search(qvec, self.s.top_k) if h["score"] >= self.s.score_floor]
        if not hits:  # retrieval gate: never let the LLM improvise without evidence
            return {"answer": REFUSAL, "grounded": False, "sources": []}
        answer = self.provider.generate(question, [h["content"] for h in hits])
        sources = [{"n": i, **h} for i, h in enumerate(hits, 1)]
        return {"answer": answer, "grounded": answer != REFUSAL, "sources": sources}


@lru_cache
def get_rag() -> RAG:
    s = get_settings()
    return RAG(s, get_provider(s), get_store(s))
