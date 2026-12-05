import logging

import numpy as np

logger = logging.getLogger("tts.engine")


class UnknownVoice(ValueError):
    pass


class VieneuEngine:
    """Thin wrapper around the vieneu SDK so the API layer can be tested with a fake."""

    def __init__(self, device: str):
        self._device = device
        self._tts = None
        self.sample_rate = 48_000
        self.backend = "unloaded"

    def load(self) -> None:
        from vieneu import Vieneu  # heavy import, keep it out of module load

        self._tts = Vieneu(device=self._device)
        self.sample_rate = self._tts.sample_rate
        self.backend = self._tts.backend
        logger.info("loaded backend=%s device=%s", self.backend, self._device)

    def voices(self) -> list[dict]:
        return [{"id": vid, "label": label} for label, vid in self._tts.list_preset_voices()]

    def render(self, text: str, voice: str | None) -> np.ndarray:
        if voice is not None and self._tts.resolve_voice_name(voice) is None:
            raise UnknownVoice(voice)
        return self._tts.infer(text, voice=voice)
