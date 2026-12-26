"""Una trascrizione fallita deve vedersi nel report, non solo nel log."""
from pathlib import Path

import pytest

from saved_radar.report import (
    TRANSCRIPT_WARNING,
    build_markdown,
    email_html_body,
    email_text_body,
    telegram_summary_text,
)


WEEK = "2026-W53"


def _item(failed: bool) -> dict:
    return {
        "shortcode": "abc",
        "status": "ok",
        "media_type": "video",
        "analysis": {"title": "Titolo", "summary": "Riassunto", "transcript_failed": failed},
    }


@pytest.mark.parametrize("failed", [True, False])
def test_every_format_says_when_the_transcript_is_missing(failed: bool) -> None:
    items = [_item(failed)]
    for text in (
        build_markdown(WEEK, items),
        telegram_summary_text(WEEK, items, Path("r.md")),
        email_html_body(WEEK, items),
        email_text_body(WEEK, items),
    ):
        assert (TRANSCRIPT_WARNING in text) is failed
