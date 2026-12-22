"""Backend claude-api: API Anthropic con la chiave dell'utente."""
from __future__ import annotations

from ..config import CLAUDE_API, Settings
from ..media import image_as_base64_jpeg
from ..models import PreparedMedia, SavedPost
from .common import MAX_WEB_SEARCHES, instructions, parse_analysis, post_text, with_usage

_MAX_TOKENS = 16000
_MAX_CONTINUATIONS = 3
_WEB_SEARCH = {"type": "web_search_20260318", "name": "web_search", "max_uses": MAX_WEB_SEARCHES}


def _client(settings: Settings):
    from anthropic import Anthropic

    return Anthropic(api_key=settings.anthropic_api_key, max_retries=5)


def _user_content(post: SavedPost, media: PreparedMedia) -> list[dict]:
    images = [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_as_base64_jpeg(p)}}
        for p in media.image_paths
    ]
    return [*images, {"type": "text", "text": post_text(post, media)}]


def analyze(settings: Settings, post: SavedPost, media: PreparedMedia) -> dict:
    client = _client(settings)
    messages: list[dict] = [{"role": "user", "content": _user_content(post, media)}]
    input_tokens = output_tokens = 0
    for _ in range(_MAX_CONTINUATIONS + 1):
        response = client.messages.create(
            model=settings.analysis_model,
            max_tokens=_MAX_TOKENS,
            system=instructions(settings),
            tools=[_WEB_SEARCH],
            messages=messages,
        )
        input_tokens += response.usage.input_tokens
        output_tokens += response.usage.output_tokens
        if response.stop_reason != "pause_turn":
            break
        # Ricerca lunga messa in pausa dall'API: si riprende rimandando la risposta com'è.
        messages = [*messages, {"role": "assistant", "content": response.content}]
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"Analisi non completata dall'API (stop_reason: {response.stop_reason})")
    text = "".join(block.text for block in response.content if block.type == "text")
    return with_usage(parse_analysis(text), CLAUDE_API, input_tokens, output_tokens)
