"""Loopback-only simulation API. No calls are placed."""

import json
import os
from contextlib import asynccontextmanager
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import speech
import storage
from fixtures import CASES, PEOPLE
from tracing import configure

# Configure tracing before importing any module that initializes LangChain.
traced = configure()

from drills import experiment  # noqa: E402
from workflow import graph, resolve, run  # noqa: E402


@asynccontextmanager
async def lifespan(app):
    storage.init()
    storage.flush()
    yield


app = FastAPI(title="VoiceOps 2.0", lifespan=lifespan)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
app.mount("/static", StaticFiles(directory=storage.ROOT / "static"))


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.method == "POST" and request.headers.get("origin") not in (
        None,
        str(request.base_url).rstrip("/"),
    ):
        return JSONResponse({"detail": "Local requests only"}, 403)
    return await call_next(request)


@app.exception_handler(ValueError)
async def invalid(request, exc):
    return JSONResponse({"detail": str(exc)}, 409)


@app.get("/")
def home():
    return FileResponse(storage.ROOT / "static/index.html")


@app.get("/api/setup")
def setup():
    return dict(
        samples=PEOPLE,
        gemini=bool(os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_KEY_PATH")),
        whisper=bool(os.getenv("WHISPER_PATH")),
        cases=CASES,
        traced=traced,
        model=bool(os.getenv("VISITOPS_MODEL")),
    )


@app.post("/api/shifts")
def create():
    return storage.snapshot(storage.new_day())


@app.get("/api/shifts/{shift}")
def get(shift: UUID):
    return storage.snapshot(str(shift))


class Reply(BaseModel):
    customer: int = Field(ge=0, le=9)
    key: str = Field(pattern=r"^[0-9*#]?$")
    text: str = Field(default="", max_length=500)
    event: UUID


@app.post("/api/shifts/{shift}/call")
def simulate(shift: UUID, data: Reply):
    return run(str(shift), data.customer, data.key, data.text.strip(), str(data.event))


class Decision(BaseModel):
    customer: int = Field(ge=0, le=9)
    action: Literal["cancelled", "confirmed"]
    note: str = Field(min_length=5, max_length=240)


@app.post("/api/shifts/{shift}/resolve")
def release(shift: UUID, decision: Decision):
    if len(decision.note.strip()) < 5:
        raise ValueError("Record the verified resolution first")
    resolve(str(shift), decision.customer, decision.action, decision.note)
    storage.flush()
    return storage.snapshot(str(shift))


@app.post("/api/scenarios/{index}")
def scenario(index: int):
    if index not in range(len(CASES)):
        raise ValueError("Unknown scenario")
    _, key, text, expected = CASES[index]
    result = run(storage.new_day(), 0, key, text)
    return dict(result, passed=result["status"] == expected)


@app.get("/api/shifts/{shift}/evidence")
def evidence(shift: UUID):
    query = (storage.ROOT / "schedule.sql").read_text()
    synced = storage.flush()
    with storage.db() as c:
        schedule = c.execute(query, (shift,)).fetchall()
    selection = {"shift": str(shift), "handoff": True}
    return dict(
        query=query,
        rows=schedule,
        selection=selection,
        document=storage.mongo.find_one({"shift": str(shift)}) if synced else None,
        history=list(storage.mongo.find(selection)) if synced else [],
        synced=synced,
    )


@app.post("/api/shifts/{shift}/stream")
def stream(shift: UUID, data: Reply):
    def lines():
        state = dict(
            shift=str(shift),
            customer=data.customer,
            key=data.key,
            text=data.text.strip(),
            event=str(data.event),
        )
        try:
            for kind, item in graph.stream(
                state, stream_mode=["custom", "values"], version="v1"
            ):
                if kind == "custom":
                    yield json.dumps(item, ensure_ascii=False) + "\n"
                else:
                    latest = item
            yield (
                json.dumps(
                    dict(phase="result", value=dict(latest, synced=storage.flush())),
                    ensure_ascii=False,
                )
                + "\n"
            )
        except ValueError as exc:
            yield json.dumps({"error": str(exc)}) + "\n"

    return StreamingResponse(
        lines(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/drill/{index}")
def drill(index: int):
    return experiment(index)


@app.post("/api/listen")
async def listen(
    request: Request,
    engine: Literal["local", "gemini"] = "local",
    locale: Literal["", "en", "hi", "mr"] = "",
):
    from starlette.concurrency import run_in_threadpool

    mime = request.headers.get("content-type", "").split(";")[0]
    if mime not in ("audio/webm", "audio/mp4", "audio/wav", "audio/ogg"):
        raise ValueError("Unsupported audio format")
    body = bytearray()
    async for part in request.stream():
        body.extend(part)
        if len(body) > 4000000:
            raise ValueError("Record a shorter reply")
    try:
        clip = await run_in_threadpool(speech.wav, bytes(body))
        if engine == "gemini":
            return await run_in_threadpool(speech.remote, clip, "audio/wav")
        return await run_in_threadpool(speech.local, clip, locale)
    except Exception:
        raise ValueError(
            "Transcription failed. Check model settings or type the reply."
        ) from None
