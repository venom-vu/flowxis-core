import os
from dataclasses import dataclass


def _api_keys(raw: str) -> dict[str, str]:
    """Parse "client:key,client2:key2" into {key: client}."""
    keys: dict[str, str] = {}
    for item in filter(None, (p.strip() for p in raw.split(","))):
        name, sep, key = item.partition(":")
        if not sep or not name or not key:
            raise ValueError("API_KEYS must look like 'client:key,client2:key2'")
        keys[key] = name
    return keys


@dataclass(frozen=True)
class Settings:
    device: str
    api_keys: dict[str, str]
    max_concurrency: int
    queue_wait_seconds: float
    max_text_chars: int

    @classmethod
    def from_env(cls) -> "Settings":
        device = os.environ.get("DEVICE", "auto").lower()
        if device not in {"auto", "cuda", "cpu"}:
            raise ValueError("DEVICE must be auto, cuda or cpu")
        api_keys = _api_keys(os.environ.get("API_KEYS", ""))
        if not api_keys:
            raise ValueError("API_KEYS is required (format 'client:key,...')")
        return cls(
            device=device,
            api_keys=api_keys,
            max_concurrency=int(os.environ.get("MAX_CONCURRENCY", "1")),
            queue_wait_seconds=float(os.environ.get("QUEUE_WAIT_SECONDS", "5")),
            max_text_chars=int(os.environ.get("MAX_TEXT_CHARS", "1000")),
        )
