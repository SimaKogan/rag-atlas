import os

import pytest

from app.config import Settings
from app.providers import get_provider
from app.rag import RAG
from app.store import MemoryStore

DOCS = {
    "handbook": "Employees get 25 vacation days per year. Remote work is allowed up to three days "
                "per week. The office is closed on public holidays.",
    "security": "Passwords must be rotated every 90 days. Production access requires two-factor "
                "authentication. Security incidents must be reported within 24 hours.",
}


@pytest.fixture
def rag() -> RAG:
    """Offline by default. EVAL_PROVIDER=vertex runs the same suite against live Gemini."""
    s = Settings(_env_file=None, provider=os.getenv("EVAL_PROVIDER", "local"),
                 gcp_project=os.getenv("GCP_PROJECT", ""))
    r = RAG(s, get_provider(s), MemoryStore())
    for doc_id, text in DOCS.items():
        r.ingest(doc_id, text)
    return r
