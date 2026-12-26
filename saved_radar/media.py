"""Audio e fotogrammi dai video (ffmpeg), immagini pronte per i modelli."""
from __future__ import annotations

import base64
import io
import shutil
import subprocess
from pathlib import Path

from PIL import Image

_TIMEOUT_S = 180
_MAX_SIDE_PX = 1280
_JPEG_QUALITY = 80


def _run(tool: str, *args: str) -> str:
    if shutil.which(tool) is None:
        raise RuntimeError(f"{tool} non trovato: installa ffmpeg e verifica che sia nel PATH.")
    return subprocess.run(
        [tool, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True, timeout=_TIMEOUT_S
    ).stdout


def has_audio(video: Path) -> bool:
    """False per i video muti, dove una trascrizione assente è normale."""
    query = ("-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(video))
    return bool(_run("ffprobe", *query).strip())


def extract_audio(video: Path, out_path: Path) -> Path:
    _run("ffmpeg", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(out_path))
    return out_path


def extract_frame(video: Path, out_path: Path) -> Path | None:
    """Fotogramma a metà del video, None se il video non ha durata."""
    query = ("-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(video))
    duration = float(_run("ffprobe", *query).strip() or 0)
    if duration <= 0:
        return None
    _run("ffmpeg", "-y", "-ss", f"{duration / 2:.2f}", "-i", str(video), "-frames:v", "1", "-q:v", "3", str(out_path))
    return out_path if out_path.exists() else None


def image_as_base64_jpeg(path: Path) -> str:
    with Image.open(path) as source:
        image = source.convert("RGB")
    image.thumbnail((_MAX_SIDE_PX, _MAX_SIDE_PX), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=_JPEG_QUALITY, optimize=True)
    return base64.b64encode(buffer.getvalue()).decode("ascii")
