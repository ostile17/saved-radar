"""Dati finti condivisi. I test non usano rete, .env reale né la cartella data/."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from saved_radar import config
from saved_radar.config import Settings, load_settings
from saved_radar.models import SavedPost

ANALYSIS = {
    "title": "Titolo di prova",
    "language": "it",
    "topic_tags": ["uno"],
    "summary": "Riassunto di prova",
    "key_points": ["punto"],
    "considerations": "considerazione",
    "possible_developments": "sviluppo",
    "sources": [{"title": "Docs", "url": "https://example.com"}],
}


@pytest.fixture(autouse=True)
def isolated_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Nessun test deve toccare il database o i segreti veri."""
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "state.db")
    monkeypatch.setattr(config, "ENV_PATH", tmp_path / ".env")
    return tmp_path


@pytest.fixture
def settings() -> Settings:
    return load_settings({"ANALYSIS_BACKEND": "claude-subscription"})


@pytest.fixture
def analysis_json() -> str:
    return json.dumps(ANALYSIS)


@pytest.fixture
def post(tmp_path: Path) -> SavedPost:
    media_dir = tmp_path / "media" / "ABC"
    media_dir.mkdir(parents=True)
    image = media_dir / "img_00.jpg"
    Image.new("RGB", (2000, 1000), "red").save(image)
    return SavedPost(
        shortcode="ABC",
        url="https://www.instagram.com/p/ABC/",
        owner_username="autore",
        caption="Didascalia",
        posted_at=None,
        media_type="image",
        media_dir=media_dir,
        image_paths=[image],
        note="mia nota",
    )
