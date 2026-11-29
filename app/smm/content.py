import hashlib
import io
import re
import textwrap
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageDraw, ImageFont

from .models import Brand, Post

SYSTEM = "You are a senior social media strategist and copywriter. Reply with JSON only."
PILLARS = ["Expertise", "Product in action", "Social proof", "Engagement", "Offer"]
OFFER = {"en": "Message us to get this week’s offer", "ru": "Спросите нас о предложении недели"}
T = {
    "en": [("3 things to know about {niche}", "Choosing {niche} is easier when you know what to look for. Save this for later."),
           ("Inside {name}", "A look behind the scenes at {name}. Real work, no filters."),
           ("“Best decision this year”", "Words from our clients. Yours could be next."),
           ("What matters most to you in {niche}?", "Tell us in the comments. We read everything."),
           ("This week at {name}", "{offer}. Send us a message and we will tell you more.")],
    "ru": [("3 вещи, которые стоит знать про {niche}", "Выбирать {niche} проще, когда знаешь, на что смотреть. Сохраните пост, чтобы не потерять."),
           ("Как работает {name}", "Заглянем за кулисы {name}: настоящая работа без фильтров и постановки."),
           ("«Лучшее решение за этот год»", "Слова наших клиентов. Следующий отзыв может быть вашим."),
           ("Что для вас важнее всего в {niche}?", "Напишите в комментариях. Мы читаем каждый ответ."),
           ("На этой неделе в {name}", "{offer}. Напишите нам в сообщения, и мы всё расскажем.")],
}
FONTS = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"]


def _tags(b: Brand) -> list[str]:
    return ["#" + re.sub(r"\W", "", b.niche.split()[0].lower()), "#" + re.sub(r"\W", "", b.name.lower())]


def _local(b: Brand, days: int) -> list[dict]:
    lang = b.language if b.language in T else "en"
    ctx = dict(name=b.name, niche=b.niche, offer=b.offers.split(".")[0].strip() or OFFER[lang])
    return [{"pillar": PILLARS[i], "headline": h.format(**ctx), "caption": c.format(**ctx), "hashtags": _tags(b),
             "image_prompt": f"Square social media photo for a {b.niche} business, mood: {b.tone}, natural light, no text"}
            for i, (h, c) in enumerate(T[lang][:days])]


def generate_week(b: Brand, provider, days: int = 5) -> list[Post]:
    raw = None
    if fn := getattr(provider, "complete_json", None):
        raw = fn(SYSTEM, f"Brand: {b.model_dump_json()}\nCreate {days} Instagram/Facebook posts for the coming days. "
                 f"Language: {b.language}. Tone: {b.tone}. Vary the pillars (expertise, product in action, social proof, "
                 "engagement, offer). Return a JSON array; each item has: pillar, headline (max 8 words), caption "
                 "(60-120 words, ends with a call to action), hashtags (5 strings starting with #), image_prompt "
                 "(English, photographic, no text in the image, fits this business and audience).")
    raw = raw or _local(b, days)
    start = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=1)
    return [Post(id=uuid4().hex[:8], day=i + 1, platform=b.platforms[i % len(b.platforms)], pillar=r["pillar"],
                 headline=r["headline"], caption=r["caption"], hashtags=r["hashtags"], image_prompt=r["image_prompt"],
                 scheduled_at=start + timedelta(days=i)) for i, r in enumerate(raw[:days])]


def _font(size: int):
    for p in FONTS:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def _card(headline: str, brand: str) -> Image.Image:
    S, h = 1080, hashlib.md5(brand.encode()).digest()
    c1, c2 = (40 + h[0] % 120, 40 + h[1] % 120, 120 + h[2] % 120), (h[3], h[4] // 2 + 60, h[5] // 2 + 80)
    im = Image.new("RGB", (S, S)); d = ImageDraw.Draw(im)
    for y in range(S):
        d.line([(0, y), (S, y)], fill=tuple(int(a + (b - a) * y / S) for a, b in zip(c1, c2)))
    f, lines = _font(88), textwrap.wrap(headline, 18)
    y = (S - len(lines) * 108) // 2
    for ln in lines:
        d.text(((S - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill="white"); y += 108
    d.text((60, S - 90), brand, font=_font(38), fill=(255, 255, 255))
    return im


def render_image(post: Post, b: Brand, provider, media_dir: str) -> str:
    """Instagram accepts JPEG only, so every image is normalised to JPEG."""
    Path(media_dir).mkdir(parents=True, exist_ok=True)
    name = f"{post.id}.jpg"
    gen = getattr(provider, "generate_image", None)
    im = Image.open(io.BytesIO(gen(post.image_prompt))) if gen else _card(post.headline, b.name)
    im.convert("RGB").save(Path(media_dir) / name, "JPEG", quality=92)
    return name
