from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    provider: str = "local"  # local | vertex
    gcp_project: str = ""
    gcp_location: str = "us-central1"
    embed_model: str = "text-embedding-005"
    gen_model: str = "gemini-2.5-flash"
    embed_dim: int = 768
    database_url: str = ""  # empty -> in-memory store
    kafka_bootstrap: str = ""
    kafka_topic: str = "documents.ingest"
    top_k: int = 4
    min_score: float | None = None
    chunk_words: int = 120
    chunk_overlap: int = 30

    @property
    def score_floor(self) -> float:
        """Cosine floor below which a hit is not trusted. Tune per embedding model."""
        if self.min_score is not None:
            return self.min_score
        return 0.45 if self.provider == "vertex" else 0.2


@lru_cache
def get_settings() -> Settings:
    return Settings()
