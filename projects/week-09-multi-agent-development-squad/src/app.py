import asyncio
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from openai import APIError, AsyncOpenAI
from pydantic import BaseModel, Field

from .agents.coder_agent import CoderAgent
from .agents.reviewer_agent import ReviewerAgent
from .agents.spec_agent import SpecAgent
from .orchestrator import Orchestrator
from .sandbox import DockerSandbox, SandboxError


load_dotenv()
logger = logging.getLogger(__name__)


class SquadRequest(BaseModel):
    request: str = Field(min_length=1, max_length=4000)
    inject_bug: bool = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.lock = asyncio.Lock()
    yield


app = FastAPI(title="Multi-Agent Development Squad", lifespan=lifespan)


@app.get("/")
async def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/api/run")
async def run_squad(body: SquadRequest):
    if not body.request.strip():
        raise HTTPException(422, "Request cannot be blank")
    mode = os.getenv("SQUAD_MODE", "demo").lower()
    if mode not in {"demo", "openai"}:
        raise HTTPException(503, "SQUAD_MODE must be demo or openai")
    key = os.getenv("OPENAI_API_KEY", "")
    if mode == "openai" and not key:
        raise HTTPException(503, "OPENAI_API_KEY is required for openai mode")
    if mode == "openai" and body.inject_bug:
        raise HTTPException(422, "Bug injection is available in demo mode only")
    if app.state.lock.locked():
        raise HTTPException(429, "Another run is in progress")
    await app.state.lock.acquire()

    async def stream():
        queue: asyncio.Queue[tuple[str, dict] | None] = asyncio.Queue()

        async def emit(kind: str, data: dict):
            await queue.put((kind, data))

        async def work():
            started = time.monotonic()
            client = None
            try:
                client = AsyncOpenAI(api_key=key) if mode == "openai" else None
                model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
                squad = Orchestrator(
                    SpecAgent(client, model), CoderAgent(client, model, body.inject_bug),
                    ReviewerAgent(DockerSandbox(os.getenv("SANDBOX_IMAGE", "ad331-week09-sandbox:latest"))),
                )
                result = await squad.run(body.request, emit)
                await emit("complete", {
                    "status": result.status, "iterations": len(result.reports),
                    "elapsed_seconds": round(time.monotonic() - started, 2),
                    "code": result.code.model_dump(),
                })
            except (ValueError, APIError, SandboxError) as exc:
                logger.warning("Squad run failed: %s", type(exc).__name__)
                await emit("error", {"message": str(exc) if isinstance(exc, (ValueError, SandboxError)) else "Model service failed."})
            finally:
                try:
                    if client:
                        await client.close()
                finally:
                    await queue.put(None)
                    app.state.lock.release()

        task = asyncio.create_task(work())
        try:
            while (item := await queue.get()) is not None:
                kind, data = item
                yield f"event: {kind}\ndata: {json.dumps(data)}\n\n"
        finally:
            # Keep running after a client disconnects so sandbox cleanup can finish.
            if task.done():
                await task

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
