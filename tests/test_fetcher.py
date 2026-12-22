"""Lettura del canale e download dei post, con Telegram e yt-dlp finti."""
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from saved_radar import fetcher, inbox
from saved_radar.config import ConfigError, load_settings
from saved_radar.models import InboxItem


def item(code: str) -> InboxItem:
    return InboxItem(code, inbox.canonical_url(code), "nota", 1, None)


class FakeTelegram:
    def __init__(self, texts: list[str], authorized: bool = True) -> None:
        self.messages = [SimpleNamespace(message=t, entities=None, id=i, date=None) for i, t in enumerate(texts)]
        self.authorized = authorized
        self.connected = False

    def connect(self) -> None:
        self.connected = True

    def disconnect(self) -> None:
        self.connected = False

    def is_user_authorized(self) -> bool:
        return self.authorized

    def get_entity(self, chat_id: int) -> int:
        return chat_id

    def iter_messages(self, _inbox, limit: int):
        return iter(self.messages[:limit])


@pytest.fixture
def tg_settings():
    return load_settings({"TG_API_ID": "1", "TG_API_HASH": "h", "TG_INBOX_CHAT": "-100"})


def test_inbox_returns_new_links_oldest_first(tg_settings, monkeypatch) -> None:
    url = "https://www.instagram.com/p/{}/"
    client = FakeTelegram([url.format("C") + " mia nota", url.format("B"), url.format("C"), url.format("A")])
    monkeypatch.setattr(inbox, "make_client", lambda _s: client)
    items = inbox.read_inbox(tg_settings, known={"B"})
    assert [i.shortcode for i in items] == ["A", "C"]
    assert items[1].note == "mia nota" and not client.connected


def test_expired_session_explains_what_to_do(tg_settings, monkeypatch) -> None:
    client = FakeTelegram([], authorized=False)
    monkeypatch.setattr(inbox, "make_client", lambda _s: client)
    with pytest.raises(ConfigError, match="setup_telegram_inbox"):
        inbox.read_inbox(tg_settings, known=set())
    assert not client.connected


def test_missing_channel_or_credentials_are_explained() -> None:
    with pytest.raises(ConfigError, match="TG_INBOX_CHAT"):
        inbox.read_inbox(load_settings({}), known=set())
    with pytest.raises(ConfigError, match="TG_API_ID"):
        inbox.make_client(load_settings({}))


class FakeYdl:
    info: dict | None = {}

    def __init__(self, opts: dict) -> None:
        self.folder = Path(opts["outtmpl"]).parent

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        return None

    def extract_info(self, _url: str, **_kwargs):
        return self.info

    def process_ie_result(self, _info: dict, download: bool) -> None:
        (self.folder / "video.mp4").write_bytes(b"x")


class FakeImage:
    chunks = [b"img"]

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        return None

    def raise_for_status(self) -> None:
        return None

    def iter_content(self, chunk_size: int):
        return iter(self.chunks)


@pytest.fixture
def fake_social(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(fetcher, "MEDIA_DIR", tmp_path / "media")
    monkeypatch.setattr(fetcher.yt_dlp, "YoutubeDL", FakeYdl)
    monkeypatch.setattr(fetcher.requests, "get", lambda _url, **_kwargs: FakeImage())
    return lambda info: monkeypatch.setattr(FakeYdl, "info", info)


def test_carousel_downloads_the_largest_images_up_to_the_limit(settings, fake_social) -> None:
    slide = {"thumbnails": [{"url": "https://piccola", "width": 1, "height": 1}, {"url": "https://grande", "width": 9, "height": 9}]}
    assert fetcher._best_image_url(slide) == "https://grande"
    fake_social({"_type": "playlist", "entries": [slide] * 5, "description": "testo", "timestamp": 86400})
    post = fetcher.fetch_post(item("A"), replace(settings, max_images_per_post=2))
    assert (post.media_type, len(post.image_paths), post.caption, post.note) == ("carousel", 2, "testo", "nota")
    assert post.posted_at == datetime(1970, 1, 2, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    ("info", "kind"), [({"formats": [{}], "channel": "autore"}, "video"), ({"thumbnail": "https://u"}, "image")]
)
def test_single_posts(settings, fake_social, info: dict, kind: str) -> None:
    fake_social(info)
    post = fetcher.fetch_post(item("A"), settings)
    assert post.media_type == kind and len(post.video_paths + post.image_paths) == 1


@pytest.mark.parametrize("info", [None, {}])
def test_unreadable_post_is_a_failure_and_leaves_no_files(settings, fake_social, monkeypatch, info) -> None:
    fake_social(info)
    monkeypatch.setattr(fetcher, "read_inbox", lambda _s, _k: [item("A")])
    posts, failures = fetcher.fetch_new_posts(settings, set())
    assert posts == [] and failures[0].item.shortcode == "A"
    assert not (fetcher.MEDIA_DIR / "A").exists()


def test_images_must_be_https_and_not_huge(settings, fake_social, monkeypatch) -> None:
    fake_social({"thumbnail": "http://u"})
    with pytest.raises(RuntimeError, match="non valido"):
        fetcher.fetch_post(item("A"), settings)
    monkeypatch.setattr(fetcher, "_MAX_IMAGE_BYTES", 2)
    fake_social({"thumbnail": "https://u"})
    with pytest.raises(RuntimeError, match="troppo grande"):
        fetcher.fetch_post(item("A"), settings)
    assert not (fetcher.MEDIA_DIR / "A").exists()


def test_run_limit_is_respected(settings, fake_social, monkeypatch) -> None:
    fake_social({"thumbnail": "https://u"})
    monkeypatch.setattr(fetcher, "read_inbox", lambda _s, _k: [item(c) for c in "ABC"])
    monkeypatch.setattr(fetcher.time, "sleep", lambda _s: None)
    posts, _ = fetcher.fetch_new_posts(replace(settings, max_posts_per_run=2), set())
    assert [p.shortcode for p in posts] == ["A", "B"]
