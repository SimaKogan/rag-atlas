import json

import httpx

from ..config import Settings


class DryRunPublisher:
    """Safe default: nothing leaves your machine."""

    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def publish(self, post, image_url: str) -> str:
        return f"dry-run-{post.id}"

    def reply(self, recipient_id: str, text: str) -> None:
        self.sent.append((recipient_id, text))


class MetaPublisher:
    """Instagram Content Publishing API + Facebook Page API (Graph API)."""

    def __init__(self, s: Settings, client: httpx.Client | None = None):
        self.s, self.http = s, client or httpx.Client(timeout=30)

    def _post(self, path: str, **data) -> dict:
        r = self.http.post(f"https://graph.facebook.com/{self.s.graph_version}/{path}",
                           data={**data, "access_token": self.s.meta_page_token})
        if r.status_code >= 400:
            raise RuntimeError(r.json().get("error", {}).get("message", r.text))
        return r.json()

    def publish(self, post, image_url: str) -> str:
        if not image_url.startswith("https://"):
            raise RuntimeError("PUBLIC_BASE_URL must be a public https URL: Meta downloads the image itself")
        text = f"{post.caption}\n\n{' '.join(post.hashtags)}"
        if post.platform == "instagram":
            c = self._post(f"{self.s.meta_ig_user_id}/media", image_url=image_url, caption=text)
            return self._post(f"{self.s.meta_ig_user_id}/media_publish", creation_id=c["id"])["id"]
        return self._post(f"{self.s.meta_page_id}/photos", url=image_url, caption=text)["id"]

    def reply(self, recipient_id: str, text: str) -> None:
        self._post("me/messages", recipient=json.dumps({"id": recipient_id}),
                   message=json.dumps({"text": text}), messaging_type="RESPONSE")


def get_publisher(s: Settings):
    return MetaPublisher(s) if s.publish_mode == "meta" else DryRunPublisher()
