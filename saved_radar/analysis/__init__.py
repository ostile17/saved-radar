"""Analisi di un post con il backend scelto in ANALYSIS_BACKEND."""
from __future__ import annotations

from ..config import CLAUDE_API, CLAUDE_SUBSCRIPTION, OPENAI_API, Settings, check_analysis_config
from ..models import SavedPost
from . import claude_api, claude_cli, openai_api
from .common import prepare_media

_BACKENDS = {
    CLAUDE_SUBSCRIPTION: claude_cli.analyze,
    CLAUDE_API: claude_api.analyze,
    OPENAI_API: openai_api.analyze,
}


def analyze_post(settings: Settings, post: SavedPost) -> dict:
    check_analysis_config(settings)
    media = prepare_media(settings, post)
    analysis = _BACKENDS[settings.analysis_backend](settings, post, media)
    return {**analysis, "transcript_failed": media.transcript_failed}
