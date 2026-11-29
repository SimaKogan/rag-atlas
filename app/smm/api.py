import hashlib
import hmac
import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse
from starlette.concurrency import run_in_threadpool

from ..config import Settings, get_settings
from ..rag import RAG, get_rag
from . import content
from .models import Brand, Store
from .publisher import get_publisher

router = APIRouter(prefix="/smm", tags=["smm"])
FALLBACK = {"en": "Thanks for your message! A manager will get back to you shortly.",
            "ru": "Спасибо за сообщение! Менеджер скоро свяжется с вами."}


class Ctx:
    def __init__(self, settings: Settings, store: Store, publisher):
        self.settings, self.store, self.publisher = settings, store, publisher


@lru_cache
def get_ctx() -> Ctx:
    s = get_settings()
    return Ctx(s, Store(Path(s.data_dir) / "smm.json"), get_publisher(s))


def generate(ctx: Ctx, rag: RAG, days: int = 5) -> int:
    st = ctx.store
    if not st.brand:
        raise HTTPException(409, "Save the brand profile first")
    new = content.generate_week(st.brand, rag.provider, min(max(days, 1), 7))
    for p in new:
        p.image_file = content.render_image(p, st.brand, rag.provider, ctx.settings.media_dir)
        if ctx.settings.auto_approve:
            p.status = "approved"
    st.posts = [p for p in st.posts if p.status == "published"] + new
    st.save()
    return len(new)


def publish(ctx: Ctx, post) -> None:
    url = f"{ctx.settings.public_base_url.rstrip('/')}/media/{post.image_file}"
    try:
        post.external_id, post.status, post.error = ctx.publisher.publish(post, url), "published", ""
    except Exception as e:  # keep the pipeline alive, surface the reason in the UI
        post.status, post.error = "failed", str(e)[:300]
    ctx.store.save()


def publish_due(ctx: Ctx) -> int:
    due = [p for p in ctx.store.posts if p.status == "approved" and p.scheduled_at <= datetime.now()]
    for p in due:
        publish(ctx, p)
    return len(due)


def autopilot_tick(ctx: Ctx, rag: RAG) -> None:
    """Plan a new week when nothing is queued, then publish whatever is due."""
    pending = [p for p in ctx.store.posts if p.status in ("draft", "approved")]
    if ctx.store.brand and not pending:
        generate(ctx, rag)
    publish_due(ctx)


@router.get("/state")
def state(ctx: Ctx = Depends(get_ctx)):
    s, st = ctx.settings, ctx.store
    return {"mode": s.publish_mode, "autopilot": s.autopilot, "auto_approve": s.auto_approve,
            "brand": st.brand, "posts": st.posts, "leads": st.leads[-20:]}


@router.post("/brand")
def set_brand(brand: Brand, ctx: Ctx = Depends(get_ctx), rag: RAG = Depends(get_rag)):
    ctx.store.brand = brand
    ctx.store.save()
    rag.ingest("brand-profile", f"{brand.name} is a {brand.niche} business. Audience: {brand.audience}. {brand.offers}")
    return brand


@router.post("/generate")
def generate_week(days: int = 5, ctx: Ctx = Depends(get_ctx), rag: RAG = Depends(get_rag)):
    return {"created": generate(ctx, rag, days)}


def _get(ctx: Ctx, post_id: str):
    try:
        return ctx.store.post(post_id)
    except StopIteration:
        raise HTTPException(404, "Post not found")


@router.post("/posts/{post_id}/approve")
def approve(post_id: str, ctx: Ctx = Depends(get_ctx)):
    p = _get(ctx, post_id)
    p.status = "approved"
    ctx.store.save()
    return p


@router.post("/posts/{post_id}/publish")
def publish_now(post_id: str, ctx: Ctx = Depends(get_ctx)):
    p = _get(ctx, post_id)
    publish(ctx, p)
    return p


@router.post("/publish-due")
def publish_due_endpoint(ctx: Ctx = Depends(get_ctx)):
    return {"published": publish_due(ctx)}


@router.get("/webhook")
def verify(request: Request, ctx: Ctx = Depends(get_ctx)):
    q, token = request.query_params, ctx.settings.meta_verify_token
    if token and q.get("hub.mode") == "subscribe" and hmac.compare_digest(q.get("hub.verify_token", ""), token):
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(403)


def _handle(payload: dict, ctx: Ctx, rag: RAG) -> None:
    lang = ctx.store.brand.language if ctx.store.brand and ctx.store.brand.language in FALLBACK else "en"
    for entry in payload.get("entry", []):
        for ev in entry.get("messaging", []):
            msg = ev.get("message") or {}
            if msg.get("is_echo") or not msg.get("text"):
                continue
            res = rag.ask(msg["text"])  # answers strictly from the business knowledge base
            ctx.store.leads.append({"user": ev["sender"]["id"], "question": msg["text"], "answered": res["grounded"],
                                    "at": datetime.now().isoformat(timespec="seconds")})
            ctx.publisher.reply(ev["sender"]["id"], res["answer"] if res["grounded"] else FALLBACK[lang])
    ctx.store.save()


@router.post("/webhook")
async def incoming(request: Request, ctx: Ctx = Depends(get_ctx), rag: RAG = Depends(get_rag)):
    raw, secret = await request.body(), ctx.settings.meta_app_secret
    if secret:
        good = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(request.headers.get("x-hub-signature-256", ""), good):
            raise HTTPException(403, "Bad signature")
    await run_in_threadpool(_handle, json.loads(raw or b"{}"), ctx, rag)
    return {"ok": True}
