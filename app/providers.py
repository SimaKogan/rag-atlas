import hashlib
import math
import re

from .config import Settings

WORD = re.compile(r"\w+", re.UNICODE)
STOP = {"the", "and", "what", "how", "does", "for", "are", "who", "when", "which",
        "with", "that", "this", "from", "have", "can", "you", "your", "our", "was"}
REFUSAL = "I don't know based on the provided documents."
SYSTEM = (
    "Answer using ONLY the numbered context passages. Cite every claim as [n]. "
    f"If the context does not contain the answer, reply exactly: {REFUSAL}"
)


def _words(text: str) -> set[str]:
    return {w for w in WORD.findall(text.lower()) if len(w) >= 3 and w not in STOP}


class LocalProvider:
    """Deterministic offline provider: hashed bag-of-words vectors, extractive answers.
    Lets the whole pipeline (and the test suite) run with no cloud and no flakiness."""

    def __init__(self, dim: int):
        self.dim = dim

    def embed(self, texts: list[str], query: bool = False) -> list[list[float]]:
        out = []
        for t in texts:
            v = [0.0] * self.dim
            for w in _words(t):
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % self.dim] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / norm for x in v])
        return out

    def generate(self, question: str, contexts: list[str]) -> str:
        qw, best = _words(question), (0, "", 0)
        for i, ctx in enumerate(contexts, 1):
            for sent in re.split(r"(?<=[.!?])\s+", ctx):
                score = len(qw & _words(sent))
                if score > best[0]:
                    best = (score, sent.strip(), i)
        return f"{best[1]} [{best[2]}]" if best[1] else REFUSAL


class VertexProvider:
    """Gemini embeddings + generation on Vertex AI via the google-genai SDK."""

    def __init__(self, s: Settings):
        from google import genai
        from google.genai import types

        self.s, self.types = s, types
        self.client = genai.Client(vertexai=True, project=s.gcp_project, location=s.gcp_location)

    def embed(self, texts: list[str], query: bool = False) -> list[list[float]]:
        cfg = self.types.EmbedContentConfig(
            task_type="RETRIEVAL_QUERY" if query else "RETRIEVAL_DOCUMENT",
            output_dimensionality=self.s.embed_dim,
        )
        out: list[list[float]] = []
        for i in range(0, len(texts), 50):
            res = self.client.models.embed_content(
                model=self.s.embed_model, contents=texts[i : i + 50], config=cfg
            )
            out += [e.values for e in res.embeddings]
        return out

    def generate(self, question: str, contexts: list[str]) -> str:
        ctx = "\n\n".join(f"[{i}] {c}" for i, c in enumerate(contexts, 1))
        res = self.client.models.generate_content(
            model=self.s.gen_model,
            contents=f"Context:\n{ctx}\n\nQuestion: {question}",
            config=self.types.GenerateContentConfig(system_instruction=SYSTEM, temperature=0.1),
        )
        return (res.text or "").strip() or REFUSAL
    def complete_json(self, system: str, prompt: str):
        import json

        res = self.client.models.generate_content(
            model=self.s.gen_model, contents=prompt,
            config=self.types.GenerateContentConfig(
                system_instruction=system, response_mime_type="application/json", temperature=0.8),
        )
        return json.loads(res.text)

    def generate_image(self, prompt: str) -> bytes:
        res = self.client.models.generate_images(
            model=self.s.image_model, prompt=prompt,
            config=self.types.GenerateImagesConfig(number_of_images=1, aspect_ratio="1:1"),
        )
        return res.generated_images[0].image.image_bytes


def get_provider(s: Settings):
    return VertexProvider(s) if s.provider == "vertex" else LocalProvider(s.embed_dim)
