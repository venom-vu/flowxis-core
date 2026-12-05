# tts-vieneu API (v1)

The service only renders. It stores nothing: the caller receives the bytes and keeps them.
Every endpoint except `/healthz` needs `Authorization: Bearer <key>`.

| Endpoint | Purpose |
|---|---|
| `GET /healthz` | `200` ready, `503` model still loading, `500` load failed. No auth. |
| `GET /v1/tts/voices` | `{"voices": [{"id", "label"}]}` |
| `POST /v1/tts/render` | Body `{"text": str, "voice": str \| null}` → `audio/wav` (16-bit PCM, 48 kHz) |

Render response headers: `X-Audio-Duration` (s), `X-Render-Seconds` (s), `X-Backend` (`pytorch` or `onnx`).

| Status | Meaning |
|---|---|
| 401 | missing or wrong API key |
| 413 | text longer than `MAX_TEXT_CHARS` |
| 422 | empty text, unknown voice, or text that produced no speech |
| 429 | all render slots busy for `QUEUE_WAIT_SECONDS`; retry after `Retry-After` |
| 503 | model not loaded yet |

Not in v1: streaming, voice cloning, async jobs.

```
curl -X POST http://HOST:8000/v1/tts/render \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"text":"Xin chào"}' -o out.wav
```
