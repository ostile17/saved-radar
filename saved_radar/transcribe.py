"""Trascrizione locale con faster-whisper (il modello si scarica al primo uso)."""
from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _model(name: str, device: str):
    from faster_whisper import WhisperModel

    log.info("Carico il modello Whisper %s (%s)", name, device)
    return WhisperModel(name, device=device, compute_type="int8" if device == "cpu" else "float16")


def transcribe_audio(audio_path: Path, model_name: str, device: str) -> tuple[str, str]:
    """Restituisce (testo, lingua)."""
    segments, info = _model(model_name, device).transcribe(str(audio_path), vad_filter=True, beam_size=1)
    return " ".join(s.text.strip() for s in segments).strip(), info.language
