# Build one of two targets:
#   docker build --target gpu -t flowxis/tts-vieneu:gpu .
#   docker build --target cpu -t flowxis/tts-vieneu:cpu .

# ---- GPU: PyTorch + CUDA 12.4 (still ships kernels that run on Pascal / GTX 1050 Ti)
FROM pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime AS gpu
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 HF_HOME=/models
WORKDIR /srv
COPY requirements-base.txt requirements-gpu.txt ./
RUN pip install -r requirements-gpu.txt && pip install --no-deps vieneu==3.8.6
COPY app ./app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=300s --retries=3 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz', timeout=4)"
# One worker on purpose: the model lives in this process and concurrency is gated by MAX_CONCURRENCY.
CMD ["uvicorn", "app.asgi:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

# ---- CPU: no torch, VieNeu runs on ONNX Runtime
FROM python:3.11-slim AS cpu
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 HF_HOME=/models
WORKDIR /srv
COPY requirements-base.txt ./
RUN pip install -r requirements-base.txt && pip install --no-deps vieneu==3.8.6
COPY app ./app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=300s --retries=3 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz', timeout=4)"
CMD ["uvicorn", "app.asgi:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
