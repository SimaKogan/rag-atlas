import urllib.parse
from datetime import datetime

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app
from app.providers import LocalProvider
from app.rag import get_rag
from app.smm import content
from app.smm.api import Ctx, get_ctx
from app.smm.models import Brand, Post, Store
from app.smm.publisher import DryRunPublisher, MetaPublisher

BRAND = Brand(name="Acme Cafe", niche="coffee shop", audience="students", offers="We open at 9am.")


def make_post(platform="instagram"):
    return Post(id="a", day=1, platform=platform, pillar="x", headline="h", caption="c", hashtags=["#a"],
                image_prompt="p", scheduled_at=datetime.now())


def test_local_week_is_complete_and_alternates_platforms():
    posts = content.generate_week(BRAND, LocalProvider(768), days=5)
    assert len(posts) == 5
    assert all(p.headline and p.caption and p.hashtags and p.image_prompt for p in posts)
    assert [p.platform for p in posts[:3]] == ["instagram", "facebook", "instagram"]
    assert posts == sorted(posts, key=lambda p: p.scheduled_at)


def test_images_are_jpeg(tmp_path):
    name = content.render_image(make_post(), BRAND, LocalProvider(768), str(tmp_path))
    assert (tmp_path / name).read_bytes()[:3] == b"\xff\xd8\xff"


def test_instagram_publish_is_two_step_with_token():
    calls = []

    def handler(req):
        calls.append((req.url.path, dict(urllib.parse.parse_qsl(req.content.decode()))))
        return httpx.Response(200, json={"id": "m9" if "media_publish" in req.url.path else "c1"})

    s = Settings(_env_file=None, meta_ig_user_id="IG1", meta_page_id="P1", meta_page_token="tok")
    pub = MetaPublisher(s, httpx.Client(transport=httpx.MockTransport(handler)))
    assert pub.publish(make_post(), "https://x.io/media/a.jpg") == "m9"
    assert calls[0][0].endswith("/IG1/media") and calls[0][1]["image_url"] == "https://x.io/media/a.jpg"
    assert calls[1][0].endswith("/IG1/media_publish") and calls[1][1]["creation_id"] == "c1"
    assert calls[1][1]["access_token"] == "tok"


def test_meta_rejects_non_public_image_url():
    with pytest.raises(RuntimeError):
        MetaPublisher(Settings(_env_file=None)).publish(make_post(), "http://localhost:8000/media/a.jpg")


def test_end_to_end_dry_run(rag, tmp_path):
    s = Settings(_env_file=None, media_dir=str(tmp_path / "m"), data_dir=str(tmp_path), auto_approve=True)
    pub = DryRunPublisher()
    ctx = Ctx(s, Store(tmp_path / "s.json"), pub)
    app.dependency_overrides[get_rag] = lambda: rag
    app.dependency_overrides[get_ctx] = lambda: ctx
    c = TestClient(app)
    assert c.post("/smm/generate").status_code == 409  # no brand yet
    assert c.post("/smm/brand", json=BRAND.model_dump()).status_code == 200
    assert c.post("/smm/generate").json()["created"] == 5
    posts = c.get("/smm/state").json()["posts"]
    assert all(p["status"] == "approved" for p in posts)
    assert (tmp_path / "m" / posts[0]["image_file"]).exists()
    assert c.post(f"/smm/posts/{posts[0]['id']}/publish").json()["status"] == "published"
    hook = {"entry": [{"messaging": [{"sender": {"id": "u1"}, "message": {"text": "When do you open?"}}]}]}
    assert c.post("/smm/webhook", json=hook).status_code == 200
    assert "9am" in pub.sent[0][1]  # the lead bot answered from the business knowledge base
    app.dependency_overrides.clear()
