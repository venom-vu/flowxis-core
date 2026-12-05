# flowxis-core

Render backends for the flowxis SaaS. Each render type is its own service under `services/`;
callers talk to it over HTTP and store the results themselves.

| Service | Status |
|---|---|
| `services/tts-vieneu` | Vietnamese TTS (VieNeu v3 Turbo), GPU first, CPU fallback |

## Run on the GPU VPS

```bash
cd deploy
cp .env.example .env && nano .env      # set API_KEYS
docker compose --profile gpu up -d --build
docker compose logs -f tts-gpu         # first start downloads weights, ~2 min
curl localhost:8000/healthz            # 503 {"status":"loading"} until ready, then 200
```

CPU only: use `--profile cpu` (service `tts-cpu`). Stop one profile before starting the other.
API reference: `docs/api-contract.md`.

## Tests (no GPU or model needed)

```bash
cd services/tts-vieneu
pip install -r requirements-base.txt httpx pytest
python -m pytest tests
```

## Adding another service

Create `services/<name>/` with its own Dockerfile and app, add a service to `deploy/compose.yml`,
and keep the HTTP contract under `/v1/<type>/...`.
