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
    image_model: str = "imagen-4.0-generate-001"
    publish_mode: str = "dry-run"  # dry-run | meta
    autopilot: bool = False  # background loop: plan, approve and publish by itself
    auto_approve: bool = False
    public_base_url: str = "http://localhost:8000"  # Meta downloads images from here (must be public https)
    graph_version: str = "v21.0"
    meta_page_id: str = ""
    meta_ig_user_id: str = ""
    meta_page_token: str = ""
    meta_verify_token: str = ""
    meta_app_secret: str = ""
    media_dir: str = "media"
    data_dir: str = "data"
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
