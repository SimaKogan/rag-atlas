import json
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

Platform = Literal["instagram", "facebook"]


class Brand(BaseModel):
    name: str = Field(min_length=1)
    niche: str = Field(min_length=2)
    audience: str = ""
    tone: str = "friendly"
    offers: str = ""  # products, prices, hours, FAQ: also becomes the lead bot's knowledge
    language: str = "en"
    platforms: list[Platform] = ["instagram", "facebook"]


class Post(BaseModel):
    id: str
    day: int
    platform: Platform
    pillar: str
    headline: str
    caption: str
    hashtags: list[str]
    image_prompt: str
    image_file: str = ""
    scheduled_at: datetime
    status: Literal["draft", "approved", "published", "failed"] = "draft"
    external_id: str = ""
    error: str = ""


class Store:
    """JSON-file persistence: enough for one account, swap for a database later."""

    def __init__(self, path):
        self.path = Path(path)
        self.brand: Brand | None = None
        self.posts: list[Post] = []
        self.leads: list[dict] = []
        if self.path.exists():
            d = json.loads(self.path.read_text())
            self.brand = Brand(**d["brand"]) if d.get("brand") else None
            self.posts = [Post(**p) for p in d.get("posts", [])]
            self.leads = d.get("leads", [])

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({
            "brand": self.brand.model_dump() if self.brand else None,
            "posts": [p.model_dump(mode="json") for p in self.posts],
            "leads": self.leads,
        }, ensure_ascii=False))

    def post(self, post_id: str) -> Post:
        return next(p for p in self.posts if p.id == post_id)
