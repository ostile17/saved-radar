"""Messaggi in uscita (nessun invio reale)."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from saved_radar import deliver
from saved_radar.config import load_settings
from saved_radar.report import email_html_body, telegram_summary_text

EMAIL = {"EMAIL_SMTP_HOST": "h", "EMAIL_SMTP_USER": "io@example.com", "EMAIL_TO": "a@example.com, b@example.com"}


def test_unconfigured_channels_are_skipped() -> None:
    settings = load_settings({})
    assert deliver.send_telegram(settings, "x") is False
    assert deliver.send_email(settings, "x", "x", "x") is False


def test_split_keeps_lines_whole() -> None:
    lines = [f"<b>riga {i}</b>" for i in range(50)]
    chunks = deliver.split_text("\n".join(lines), 100)
    assert all(len(c) <= 100 for c in chunks)
    assert "\n".join(chunks).split("\n") == lines


@pytest.mark.parametrize("ok", [True, False])
def test_telegram_sends_message_then_report(tmp_path: Path, monkeypatch, ok: bool) -> None:
    calls: list[str] = []

    def fake_post(url, **_kwargs):
        calls.append(url.rsplit("/", 1)[1])
        return SimpleNamespace(ok=ok, status_code=400, text="errore")

    monkeypatch.setattr(deliver.requests, "post", fake_post)
    report = tmp_path / "r.md"
    report.write_text("x", encoding="utf-8")
    settings = load_settings({"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "1"})
    assert deliver.send_telegram(settings, "ciao", report) is ok
    assert calls == (["sendMessage", "sendDocument"] if ok else ["sendMessage"])


def test_email_has_recipients_and_attachment(tmp_path: Path) -> None:
    report = tmp_path / "2026-W52.md"
    report.write_text("contenuto", encoding="utf-8")
    message = deliver.build_email(load_settings(EMAIL), "Oggetto", "<p>x</p>", "x", report)
    assert message["From"] == "io@example.com" and message["To"] == "a@example.com, b@example.com"
    assert [a.get_filename() for a in message.iter_attachments()] == ["2026-W52.md"]


@pytest.mark.parametrize("security", ["tls", "ssl"])
def test_email_connection_is_always_encrypted(monkeypatch, security: str) -> None:
    steps: list[str] = []

    class FakeSmtp:
        def __init__(self, *_args, **kwargs) -> None:
            steps.append("ssl" if "context" in kwargs else "plain")

        def __enter__(self):
            return self

        def __exit__(self, *_exc) -> None:
            return None

        def starttls(self, context) -> None:
            steps.append("starttls")

        def login(self, *_args) -> None:
            steps.append("login")

        def send_message(self, _message) -> None:
            steps.append("send")

    monkeypatch.setattr(deliver.smtplib, "SMTP", FakeSmtp)
    monkeypatch.setattr(deliver.smtplib, "SMTP_SSL", FakeSmtp)
    assert deliver.send_email(load_settings({**EMAIL, "EMAIL_SECURITY": security}), "s", "h", "t")
    assert steps == (["plain", "starttls"] if security == "tls" else ["ssl"]) + ["login", "send"]


def test_third_party_text_is_escaped_everywhere() -> None:
    bad = "<script>x</script>"
    analysis = {"title": bad, "summary": bad, "topic_tags": [bad], "key_points": [bad], "user_note": bad,
                "considerations": bad, "possible_developments": bad, "sources": [{"title": bad, "url": 'https://a"b'}]}  # fmt: skip
    items = [
        {"shortcode": "A", "status": "ok", "owner_username": bad, "media_type": bad, "post_url": "u", "analysis": analysis},
        {"shortcode": "B", "status": bad, "post_url": "u", "analysis": None},
    ]
    for body in (email_html_body("2026-W52", items), telegram_summary_text("2026-W52", items, Path("r.md"))):
        assert "<script" not in body and 'a"b' not in body
