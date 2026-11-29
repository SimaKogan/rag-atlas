import math

from .config import Settings


def _cos(a: list[float], b: list[float]) -> float:
    d = sum(x * y for x, y in zip(a, b))
    return d / ((math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))) or 1.0)


class MemoryStore:
    def __init__(self):
        self.rows: list[dict] = []

    def add(self, doc_id: str, chunks: list[str], vectors: list[list[float]]) -> None:
        self.rows = [r for r in self.rows if r["doc_id"] != doc_id]  # re-ingest replaces
        self.rows += [{"doc_id": doc_id, "content": c, "vec": v} for c, v in zip(chunks, vectors)]

    def search(self, vec: list[float], k: int) -> list[dict]:
        scored = sorted(((_cos(vec, r["vec"]), r) for r in self.rows), key=lambda x: -x[0])
        return [{"doc_id": r["doc_id"], "content": r["content"], "score": s} for s, r in scored[:k]]

    def count(self) -> int:
        return len(self.rows)


class PgVectorStore:
    """Postgres + pgvector (works on Cloud SQL / AlloyDB for PostgreSQL)."""

    def __init__(self, url: str, dim: int):
        import psycopg
        from pgvector.psycopg import register_vector

        self.conn = psycopg.connect(url, autocommit=True)
        self.conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        register_vector(self.conn)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS chunks (id BIGSERIAL PRIMARY KEY, doc_id TEXT NOT NULL, "
            f"content TEXT NOT NULL, embedding vector({dim}))"
        )
        self.conn.execute("CREATE INDEX IF NOT EXISTS chunks_doc ON chunks (doc_id)")
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS chunks_hnsw ON chunks USING hnsw (embedding vector_cosine_ops)"
        )

    def add(self, doc_id, chunks, vectors) -> None:
        import numpy as np

        with self.conn.transaction():
            self.conn.execute("DELETE FROM chunks WHERE doc_id = %s", (doc_id,))
            with self.conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO chunks (doc_id, content, embedding) VALUES (%s, %s, %s)",
                    [(doc_id, c, np.array(v, dtype=np.float32)) for c, v in zip(chunks, vectors)],
                )

    def search(self, vec, k) -> list[dict]:
        import numpy as np

        q = np.array(vec, dtype=np.float32)
        rows = self.conn.execute(
            "SELECT doc_id, content, 1 - (embedding <=> %s) FROM chunks ORDER BY embedding <=> %s LIMIT %s",
            (q, q, k),
        ).fetchall()
        return [{"doc_id": d, "content": c, "score": float(s)} for d, c, s in rows]

    def count(self) -> int:
        return self.conn.execute("SELECT count(*) FROM chunks").fetchone()[0]


def get_store(s: Settings):
    return PgVectorStore(s.database_url, s.embed_dim) if s.database_url else MemoryStore()
