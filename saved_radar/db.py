"""Stato SQLite dei post già elaborati."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from . import config

# Dopo quanti run falliti smettere di ritentare un post.
MAX_ATTEMPTS = 3
STATUS_OK = "ok"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS processed_posts (
    shortcode      TEXT PRIMARY KEY,
    owner_username TEXT,
    post_url       TEXT NOT NULL,
    media_type     TEXT,
    posted_at      TEXT,
    processed_at   TEXT NOT NULL,
    status         TEXT NOT NULL,
    analysis_json  TEXT,
    report_week    TEXT NOT NULL,
    attempts       INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_processed_week ON processed_posts(report_week);
"""

_UPSERT = """
INSERT INTO processed_posts
    (shortcode, owner_username, post_url, media_type, posted_at, processed_at, status, analysis_json, report_week)
VALUES (?,?,?,?,?,?,?,?,?)
ON CONFLICT(shortcode) DO UPDATE SET
    owner_username=excluded.owner_username, post_url=excluded.post_url, media_type=excluded.media_type,
    posted_at=excluded.posted_at, processed_at=excluded.processed_at, status=excluded.status,
    analysis_json=excluded.analysis_json, report_week=excluded.report_week, attempts=attempts+1
"""


def _connect() -> sqlite3.Connection:
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(_SCHEMA)
    return conn


def known_shortcodes() -> set[str]:
    """Post da non rielaborare: riusciti, oppure falliti troppe volte."""
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT shortcode FROM processed_posts WHERE status = ? OR attempts >= ?", (STATUS_OK, MAX_ATTEMPTS)
        ).fetchall()
    return {row["shortcode"] for row in rows}


def mark_processed(
    *,
    shortcode: str,
    owner_username: str | None,
    post_url: str,
    media_type: str,
    posted_at: datetime | None,
    status: str,
    analysis: dict | None,
    report_week: str,
) -> None:
    values = (
        shortcode,
        owner_username,
        post_url,
        media_type,
        posted_at.isoformat() if posted_at else None,
        datetime.now(timezone.utc).isoformat(),
        status,
        json.dumps(analysis, ensure_ascii=False) if analysis else None,
        report_week,
    )
    with closing(_connect()) as conn, conn:
        conn.execute(_UPSERT, values)


def fetch_week(report_week: str) -> list[dict]:
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT * FROM processed_posts WHERE report_week = ? ORDER BY posted_at DESC", (report_week,)
        ).fetchall()
    return [
        {**dict(row), "analysis": json.loads(row["analysis_json"]) if row["analysis_json"] else None} for row in rows
    ]
