"""Il run completo, con canale, analisi e invii finti e database temporaneo."""
from dataclasses import replace
from pathlib import Path

import pytest

import run
from saved_radar import db, report
from saved_radar.config import load_settings
from saved_radar.models import FetchFailure, InboxItem

WEEK = "2026-W52"
FAILURE = FetchFailure(InboxItem("KO", "https://www.instagram.com/p/KO/", "", 1, None), "post <privato>")


@pytest.fixture
def world(tmp_path: Path, monkeypatch, settings):
    """Sostituisce il mondo esterno e registra gli invii."""
    sent = {"telegram": [], "email": []}
    monkeypatch.setattr(report, "REPORTS_DIR", tmp_path)
    monkeypatch.setattr(run, "PENDING_ALERT_PATH", tmp_path / "pending.txt")
    monkeypatch.setattr(run, "wait_for_network", lambda _hosts: True)
    monkeypatch.setattr(run, "send_telegram", lambda _s, text, *_a: not sent["telegram"].append(text))
    monkeypatch.setattr(run, "send_email", lambda _s, subject, html, *_a: not sent["email"].append((subject, html)))
    monkeypatch.setattr(run, "analyze_post", lambda _s, _p: {"title": "T", "summary": "S"})
    return sent


def feed(monkeypatch, posts=(), failures=()) -> None:
    monkeypatch.setattr(run, "fetch_new_posts", lambda _s, _known: (list(posts), list(failures)))


def test_report_has_posts_notes_and_failures(world, settings, post, monkeypatch, tmp_path) -> None:
    feed(monkeypatch, [post], [FAILURE])
    assert run.run(settings, WEEK) == run.EXIT_OK
    markdown = (tmp_path / f"{WEEK}.md").read_text(encoding="utf-8")
    assert "mia nota" in markdown and "Download non riuscito" in markdown
    assert "1 post analizzato, 1 non riuscito" in world["telegram"][0]
    assert "&lt;privato&gt;" in world["email"][0][1]
    assert not post.media_dir.exists()  # i file scaricati non si accumulano
    assert db.known_shortcodes() == {"ABC"}


def test_failed_post_is_retried_three_times(world, settings, monkeypatch) -> None:
    feed(monkeypatch, failures=[FAILURE])
    for expected in (set(), set(), {"KO"}):
        assert run.run(settings, WEEK) == run.EXIT_NOTHING_ANALYZED
        assert db.known_shortcodes() == expected


def test_all_analyses_failed_sends_an_alert_not_a_report(world, settings, post, monkeypatch, tmp_path) -> None:
    def broken(_settings, _post):
        raise RuntimeError("servizio <giù>")

    feed(monkeypatch, [post])
    monkeypatch.setattr(run, "analyze_post", broken)
    assert run.run(settings, WEEK) == run.EXIT_NOTHING_ANALYZED
    assert not (tmp_path / f"{WEEK}.md").exists()
    assert post.url in world["telegram"][0]


def test_channel_error_is_notified_as_valid_html(world, settings, monkeypatch) -> None:
    def broken(_settings, _known):
        raise RuntimeError("tag <b> & altro")

    monkeypatch.setattr(run, "fetch_new_posts", broken)
    assert run.run(settings, WEEK) == run.EXIT_FETCH_FAILED
    assert "&lt;b&gt; &amp; altro" in world["telegram"][0]


def test_missing_choice_stops_before_downloading(world, monkeypatch) -> None:
    monkeypatch.setattr(run, "fetch_new_posts", lambda *_a: pytest.fail("non deve scaricare"))
    assert run.run(load_settings({}), WEEK) == run.EXIT_BAD_CONFIG
    assert "ANALYSIS_BACKEND" in world["telegram"][0]


def test_offline_alert_is_sent_at_the_next_run(world, settings, monkeypatch) -> None:
    feed(monkeypatch)
    monkeypatch.setattr(run, "wait_for_network", lambda _hosts: False)
    assert run.run(settings, WEEK) == run.EXIT_NO_NETWORK
    assert world["telegram"] == []
    monkeypatch.setattr(run, "wait_for_network", lambda _hosts: True)
    assert run.run(settings, WEEK) == run.EXIT_OK
    assert "rete assente" in world["telegram"][0]


def test_unsent_alert_is_kept_for_later(world, settings, monkeypatch) -> None:
    feed(monkeypatch)
    run.save_pending_alert(run.PENDING_ALERT_PATH, "avviso")
    for name in ("send_telegram", "send_email"):
        monkeypatch.setattr(run, name, lambda *_a: False)
    run.run(settings, WEEK)
    assert run.PENDING_ALERT_PATH.read_text(encoding="utf-8") == "avviso\n"


def test_broken_chat_folder_does_not_block_the_email(world, settings, post, monkeypatch) -> None:
    feed(monkeypatch, [post])
    wrong = replace(settings, chat_bridge_url="https://example.com/", chat_lab_dir="relativa")
    assert run.run(wrong, WEEK) == run.EXIT_OK
    assert len(world["email"]) == 1
