import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .config import get_settings
from .events import publish
from .rag import RAG, get_rag
from .smm.api import autopilot_tick, get_ctx, router as smm_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    if get_settings().autopilot:
        async def loop():
            while True:
                await run_in_threadpool(autopilot_tick, get_ctx(), get_rag())
                await asyncio.sleep(60)
        task = asyncio.create_task(loop())
    yield
    if task:
        task.cancel()


app = FastAPI(title="Atlas RAG + Лента SMM studio", version="2.0.0", lifespan=lifespan)
app.include_router(smm_router)


class DocIn(BaseModel):
    doc_id: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=500_000)


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


@app.get("/health")
def health(rag: RAG = Depends(get_rag)):
    return {"status": "ok", "provider": rag.s.provider, "chunks": rag.store.count()}


@app.post("/documents", status_code=201)
def add_document(doc: DocIn, rag: RAG = Depends(get_rag)):
    return {"doc_id": doc.doc_id, "chunks": rag.ingest(doc.doc_id, doc.text)}


@app.post("/documents/upload", status_code=201)
async def upload(file: UploadFile = File(...), rag: RAG = Depends(get_rag)):
    text = (await file.read()).decode("utf-8", errors="ignore")
    name = file.filename or "upload"
    return {"doc_id": name, "chunks": await run_in_threadpool(rag.ingest, name, text)}


@app.post("/documents/async", status_code=202)
def add_document_async(doc: DocIn):
    s = get_settings()
    if not s.kafka_bootstrap:
        raise HTTPException(503, "Kafka is not configured (set KAFKA_BOOTSTRAP)")
    publish(s, doc.model_dump())
    return {"status": "queued", "doc_id": doc.doc_id}


@app.post("/ask")
def ask(body: AskIn, rag: RAG = Depends(get_rag)):
    return rag.ask(body.question)


Path(get_settings().media_dir).mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=get_settings().media_dir), name="media")
app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="ui")
