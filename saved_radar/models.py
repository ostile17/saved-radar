"""Tipi condivisi tra i moduli."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class InboxItem:
    """Link trovato nel canale Telegram, non ancora elaborato."""

    shortcode: str
    url: str
    note: str
    message_id: int
    sent_at: datetime | None


@dataclass(frozen=True)
class SavedPost:
    """Post scaricato: testo e media in `media_dir`."""

    shortcode: str
    url: str
    owner_username: str | None
    caption: str
    posted_at: datetime | None
    media_type: str  # "image" | "video" | "carousel"
    media_dir: Path
    image_paths: list[Path] = field(default_factory=list)
    video_paths: list[Path] = field(default_factory=list)
    note: str = ""  # scritta dall'utente nel messaggio Telegram


@dataclass(frozen=True)
class FetchFailure:
    item: InboxItem
    error: str


@dataclass(frozen=True)
class PreparedMedia:
    """Quello che il modello riceve dei media: immagini e trascrizione."""

    image_paths: list[Path]
    transcript: str
    language: str
    transcript_failed: bool = False  # c'era una traccia audio ma non si è potuta trascrivere
