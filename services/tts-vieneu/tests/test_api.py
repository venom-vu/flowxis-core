import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.engine import UnknownVoice
from app.main import create_app


class FakeEngine:
    sample_rate = 48_000
    backend = "fake"

    def __init__(self, delay=0.0):
        self.delay = delay

    def load(self):
        pass

    def voices(self):
        return [{"id": "A", "label": "A"}]

    def render(self, text, voice):
        if voice not in (None, "A"):
            raise UnknownVoice(voice)
        time.sleep(self.delay)
        return np.zeros(0 if text == "." else 4800, dtype=np.float32)


def make(**over):
    s = Settings(device="cpu", api_keys={"k1": "flowxis"}, max_concurrency=1,
                 queue_wait_seconds=0.05, max_text_chars=50)
    s = Settings(**{**s.__dict__, **over})
    return TestClient(create_app(s, FakeEngine(over.pop("delay", 0.0))))


H = {"Authorization": "Bearer k1"}


def ready(c):
    for _ in range(50):
        if c.get("/healthz").status_code == 200:
            return
        time.sleep(0.02)
    raise AssertionError("never ready")


def test_render_wav_and_auth():
    with make() as c:
        ready(c)
        assert c.post("/v1/tts/render", json={"text": "hi"}).status_code == 401
        assert c.post("/v1/tts/render", json={"text": "hi"}, headers={"Authorization": "Bearer x"}).status_code == 401
        r = c.post("/v1/tts/render", json={"text": "hi"}, headers=H)
        assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
        assert r.content[:4] == b"RIFF" and r.headers["x-audio-duration"] == "0.100"


def test_validation():
    with make() as c:
        ready(c)
        assert c.post("/v1/tts/render", json={"text": "x" * 51}, headers=H).status_code == 413
        assert c.post("/v1/tts/render", json={"text": "hi", "voice": "Z"}, headers=H).status_code == 422
        assert c.post("/v1/tts/render", json={"text": "."}, headers=H).status_code == 422
        assert c.post("/v1/tts/render", json={"text": ""}, headers=H).status_code == 422


def test_busy_returns_429():
    import threading
    app = create_app(Settings("cpu", {"k1": "f"}, 1, 0.05, 50), FakeEngine(delay=0.5))
    with TestClient(app) as c:
        ready(c)
        res = []
        t = threading.Thread(target=lambda: res.append(c.post("/v1/tts/render", json={"text": "a"}, headers=H)))
        t.start(); time.sleep(0.1)
        assert c.post("/v1/tts/render", json={"text": "b"}, headers=H).status_code == 429
        t.join()
        assert res[0].status_code == 200


def test_not_ready_is_503():
    class Slow(FakeEngine):
        def load(self):
            time.sleep(0.5)
    app = create_app(Settings("cpu", {"k1": "f"}, 1, 0.05, 50), Slow())
    with TestClient(app) as c:
        assert c.get("/healthz").status_code == 503
        assert c.post("/v1/tts/render", json={"text": "a"}, headers=H).status_code == 503
