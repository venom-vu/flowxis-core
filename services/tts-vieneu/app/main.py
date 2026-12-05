import asyncio
import io
import logging
import secrets
import threading
import time
from contextlib import asynccontextmanager

import numpy as np
import soundfile as sf
from anyio import to_thread
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from .config import Settings
from .engine import UnknownVoice, VieneuEngine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("tts.api")
bearer = HTTPBearer(auto_error=False)


class RenderRequest(BaseModel):
    text: str = Field(min_length=1)
    voice: str | None = None


def create_app(settings: Settings | None = None, engine=None) -> FastAPI:
    settings = settings or Settings.from_env()
    engine = engine or VieneuEngine(settings.device)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.ready = False
        app.state.load_error = None
        app.state.sem = asyncio.Semaphore(settings.max_concurrency)

        # Load in the background so /healthz can answer 503 while weights load.
        def _load():
            try:
                engine.load()
                app.state.ready = True
            except Exception as exc:  # surface in /healthz instead of dying silently
                logger.exception("model load failed")
                app.state.load_error = str(exc)

        threading.Thread(target=_load, name="model-loader", daemon=True).start()
        yield

    app = FastAPI(title="flowxis tts-vieneu", version="0.1.0", lifespan=lifespan)

    def authenticate(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
        if creds is not None:
            for key, client in settings.api_keys.items():
                if secrets.compare_digest(creds.credentials, key):
                    return client
        raise HTTPException(401, "invalid or missing API key", headers={"WWW-Authenticate": "Bearer"})

    def require_ready(request: Request) -> None:
        if not request.app.state.ready:
            raise HTTPException(503, "model is not ready", headers={"Retry-After": "10"})

    @app.get("/healthz")
    def healthz(request: Request, response: Response):
        state = request.app.state
        if state.load_error:
            response.status_code = 500
            return {"status": "failed", "error": state.load_error}
        if not state.ready:
            response.status_code = 503
            return {"status": "loading"}
        return {"status": "ok", "backend": engine.backend, "sample_rate": engine.sample_rate}

    @app.get("/v1/tts/voices", dependencies=[Depends(require_ready)])
    def voices(client: str = Depends(authenticate)):
        return {"voices": engine.voices()}

    @app.post("/v1/tts/render", dependencies=[Depends(require_ready)])
    async def render(body: RenderRequest, request: Request, client: str = Depends(authenticate)):
        if len(body.text) > settings.max_text_chars:
            raise HTTPException(413, f"text exceeds {settings.max_text_chars} characters")

        sem: asyncio.Semaphore = request.app.state.sem
        try:
            await asyncio.wait_for(sem.acquire(), timeout=settings.queue_wait_seconds)
        except asyncio.TimeoutError:
            raise HTTPException(429, "renderer is busy", headers={"Retry-After": "5"})

        started = time.perf_counter()
        try:
            audio = await to_thread.run_sync(engine.render, body.text, body.voice)
        except UnknownVoice:
            raise HTTPException(422, f"unknown voice '{body.voice}'")
        finally:
            sem.release()

        if audio.size == 0:
            raise HTTPException(422, "text produced no speech")

        elapsed = time.perf_counter() - started
        duration = audio.shape[0] / engine.sample_rate
        buf = io.BytesIO()
        sf.write(buf, np.clip(audio, -1.0, 1.0), engine.sample_rate, format="WAV", subtype="PCM_16")
        logger.info("render client=%s chars=%d audio=%.2fs took=%.2fs rtf=%.2f",
                    client, len(body.text), duration, elapsed, elapsed / duration)
        return Response(
            buf.getvalue(),
            media_type="audio/wav",
            headers={
                "X-Audio-Duration": f"{duration:.3f}",
                "X-Render-Seconds": f"{elapsed:.3f}",
                "X-Backend": engine.backend,
            },
        )

    return app
