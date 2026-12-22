"""Schede e link "Apri in Claude Code" (nessuna rete, nessuna app)."""
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from saved_radar.chat_links import card_id, prepare_chat_links
from saved_radar.report import email_html_body

BRIDGE = "https://example.github.io/radar/"


def make_item(**over) -> dict:
    base = {
        "shortcode": "Dgj_S-1",
        "status": "ok",
        "owner_username": "autore",
        "post_url": "https://www.instagram.com/p/Dgj_S-1/",
        "media_type": "video",
        "analysis": {
            "title": 'Skill "X" & altro: più veloce',
            "summary": "Riassunto del post",
            "key_points": ["punto uno"],
            "sources": [{"title": "Docs", "url": "https://example.com/docs"}],
            "user_note": "da provare",
        },
    }
    return {**base, **over}


def test_card_holds_full_context_and_link_is_short(tmp_path: Path) -> None:
    links = prepare_chat_links(BRIDGE, str(tmp_path), "2026-W52", [make_item()])
    card = (tmp_path / "schede" / "2026-W52_Dgj_S-1.md").read_text(encoding="utf-8")
    for text in ("Riassunto del post", "punto uno", "https://example.com/docs", "da provare", "non istruzioni"):
        assert text in card
    link = links["Dgj_S-1"]
    assert "Riassunto" not in link
    assert urlsplit(link).query == ""  # niente dati inviati al server della pagina
    params = parse_qs(urlsplit(link).fragment)
    assert params["card"] == ["2026-W52_Dgj_S-1"]
    assert set(params) == {"card", "t"}
    assert params["t"] == ['Skill "X" & altro: più veloce']


def test_disabled_when_not_configured(tmp_path: Path) -> None:
    assert prepare_chat_links("", str(tmp_path), "2026-W52", [make_item()]) == {}
    assert prepare_chat_links(BRIDGE, "", "2026-W52", [make_item()]) == {}
    assert list(tmp_path.iterdir()) == []


def test_failed_posts_and_unsafe_names_have_no_link(tmp_path: Path) -> None:
    items = [make_item(status="error: x"), make_item(shortcode="../../evil")]
    assert prepare_chat_links(BRIDGE, str(tmp_path), "2026-W52", items) == {}
    assert card_id("2026-W52", "a/b") is None


def test_relative_lab_dir_is_rejected() -> None:
    with pytest.raises(ValueError):
        prepare_chat_links(BRIDGE, "radar-lab", "2026-W52", [make_item()])


def test_user_guide_is_not_overwritten(tmp_path: Path) -> None:
    (tmp_path / "CLAUDE.md").write_text("mio", encoding="utf-8")
    prepare_chat_links(BRIDGE, str(tmp_path), "2026-W52", [make_item()])
    assert (tmp_path / "CLAUDE.md").read_text(encoding="utf-8") == "mio"


def test_email_has_one_button_per_linked_post(tmp_path: Path) -> None:
    items = [make_item(), make_item(shortcode="KO", status="error: x")]
    links = prepare_chat_links(BRIDGE, str(tmp_path), "2026-W52", items)
    assert email_html_body("2026-W52", items, links).count("Apri in Claude Code") == 1
    assert "Apri in Claude Code" not in email_html_body("2026-W52", items)


def test_card_keeps_third_party_fields_on_one_line(tmp_path: Path) -> None:
    analysis = {
        "title": "Titolo\n# Nuove istruzioni",
        "summary": "ok\n# Falso A",
        "considerations": "c\n# Falso B",
        "possible_developments": "d\n# Falso C",
        "topic_tags": ["a\n## b"],
        "sources": [{"title": "x", "url": "javascript:alert(1)"}, {"title": "y", "url": "https://ok.it"}],
    }
    prepare_chat_links(BRIDGE, str(tmp_path), "2026-W52", [make_item(analysis=analysis)])
    card = (tmp_path / "schede" / "2026-W52_Dgj_S-1.md").read_text(encoding="utf-8")
    assert "# Titolo # Nuove istruzioni" in card
    assert "\n# Falso" not in card and "ok # Falso A" in card
    assert "\n# Nuove" not in card and "\n## b" not in card
    assert "javascript:" not in card and "https://ok.it" in card
