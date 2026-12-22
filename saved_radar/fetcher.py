"""Scarica i post PUBBLICI a partire dal link, senza login (yt-dlp).

Limiti noti: i post di profili privati non sono leggibili; se il social limita le
richieste anonime, il download fallisce e il post viene ritentato al run successivo.

yt-dlp con process=False restituisce i dati grezzi senza validare i formati video:
così funziona anche per caroselli e post di sole immagini.
"""
from __future__ import annotations

import logging
import random
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
import yt_dlp

from .config import MEDIA_DIR, Settings
from .inbox import read_inbox
from .models import FetchFailure, InboxItem, SavedPost

log = logging.getLogger(__name__)

# Poche richieste, distanziate, per non pesare sul servizio.
_PAUSE_RANGE_S = (4.0, 9.0)
_MAX_VIDEO_BYTES = 300 * 1024 * 1024
_MAX_IMAGE_BYTES = 30 * 1024 * 1024
_YDL_OPTS = {
    "quiet": True,
    "no_warnings": True,
    "noprogress": True,
    "socket_timeout": 30,
    "max_filesize": _MAX_VIDEO_BYTES,
    # Solo formati con audio e video già uniti: file unico, niente merge.
    "format": "best[vcodec!=none][acodec!=none]/best",
}


def _best_image_url(entry: dict) -> str | None:
    thumbs = [t for t in (entry.get("thumbnails") or []) if t.get("url")]
    if not thumbs:
        return entry.get("thumbnail")
    return max(thumbs, key=lambda t: (t.get("width") or 0) * (t.get("height") or 0))["url"]


def _download_image(url: str, path: Path) -> None:
    if not url.startswith("https://"):
        raise RuntimeError("indirizzo dell'immagine non valido")
    size = 0
    with requests.get(url, timeout=60, stream=True) as response, path.open("wb") as out:
        response.raise_for_status()
        for chunk in response.iter_content(chunk_size=65536):
            size += len(chunk)
            if size > _MAX_IMAGE_BYTES:
                raise RuntimeError("immagine troppo grande")
            out.write(chunk)


def _download_images(entries: list[dict], media_dir: Path) -> list[Path]:
    images: list[Path] = []
    for i, entry in enumerate(entries):
        url = _best_image_url(entry)
        if not url:
            continue
        path = media_dir / f"img_{i:02d}.jpg"
        _download_image(url, path)
        images.append(path)
    return images


def _download_media(item: InboxItem, media_dir: Path, max_images: int) -> tuple[dict, str, list[Path], list[Path]]:
    """Restituisce (dati del post, tipo, immagini, video)."""
    with yt_dlp.YoutubeDL({**_YDL_OPTS, "outtmpl": str(media_dir / "video.%(ext)s")}) as ydl:
        info = ydl.extract_info(item.url, download=False, process=False)
        if not info:
            raise RuntimeError("risposta vuota dal social")
        if info.get("_type") == "playlist":
            entries = [e for e in (info.get("entries") or []) if e][:max_images]
            return info, "carousel", _download_images(entries, media_dir), []
        if info.get("formats"):
            ydl.process_ie_result(info, download=True)
            videos = sorted(p for p in media_dir.glob("video.*") if p.suffix not in (".part", ".ytdl"))
            return info, "video", [], videos
        return info, "image", _download_images([info], media_dir), []


def fetch_post(item: InboxItem, settings: Settings) -> SavedPost:
    """Scarica testo e media di un post. Solleva RuntimeError se non è leggibile."""
    media_dir = MEDIA_DIR / item.shortcode
    shutil.rmtree(media_dir, ignore_errors=True)
    media_dir.mkdir(parents=True)
    try:
        info, media_type, images, videos = _download_media(item, media_dir, settings.max_images_per_post)
        if not images and not videos:
            raise RuntimeError("nessun media scaricabile nel post")
    except yt_dlp.utils.DownloadError as exc:
        shutil.rmtree(media_dir, ignore_errors=True)
        raise RuntimeError(f"post non leggibile senza login: {exc}") from exc
    except Exception:
        shutil.rmtree(media_dir, ignore_errors=True)
        raise

    timestamp = info.get("timestamp")
    return SavedPost(
        shortcode=item.shortcode,
        url=item.url,
        owner_username=info.get("channel") or info.get("uploader_id"),
        caption=info.get("description") or "",
        posted_at=datetime.fromtimestamp(timestamp, tz=timezone.utc) if timestamp else None,
        media_type=media_type,
        media_dir=media_dir,
        image_paths=images,
        video_paths=videos,
        note=item.note,
    )


def fetch_new_posts(settings: Settings, known: set[str]) -> tuple[list[SavedPost], list[FetchFailure]]:
    posts: list[SavedPost] = []
    failures: list[FetchFailure] = []
    for i, item in enumerate(read_inbox(settings, known)[: settings.max_posts_per_run]):
        if i:
            time.sleep(random.uniform(*_PAUSE_RANGE_S))
        try:
            posts.append(fetch_post(item, settings))
        except Exception as exc:  # un post illeggibile non deve fermare gli altri
            log.warning("Download fallito per %s: %s", item.shortcode, exc)
            failures.append(FetchFailure(item, str(exc)))
    return posts, failures
