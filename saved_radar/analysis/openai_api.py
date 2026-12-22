"""Backend openai-api: Responses API di OpenAI con la chiave dell'utente."""
from __future__ import annotations

from ..config import OPENAI_API, Settings
from ..media import image_as_base64_jpeg
from ..models import PreparedMedia, SavedPost
from .common import MAX_WEB_SEARCHES, instructions, parse_analysis, post_text, with_usage

_MAX_OUTPUT_TOKENS = 16000


def _client(settings: Settings):
    from openai import OpenAI

    return OpenAI(api_key=settings.openai_api_key, max_retries=5)


def analyze(settings: Settings, post: SavedPost, media: PreparedMedia) -> dict:
    images = [
        {"type": "input_image", "image_url": f"data:image/jpeg;base64,{image_as_base64_jpeg(p)}"}
        for p in media.image_paths
    ]
    content = [*images, {"type": "input_text", "text": post_text(post, media)}]
    response = _client(settings).responses.create(
        model=settings.analysis_model,
        instructions=instructions(settings),
        input=[{"role": "user", "content": content}],
        tools=[{"type": "web_search"}],
        max_tool_calls=MAX_WEB_SEARCHES,
        max_output_tokens=_MAX_OUTPUT_TOKENS,
        store=False,  # non conservare i contenuti nell'account OpenAI
    )
    if response.status != "completed":
        raise RuntimeError(f"Analisi non completata dall'API (stato: {response.status})")
    analysis = parse_analysis(response.output_text)
    return with_usage(analysis, OPENAI_API, response.usage.input_tokens, response.usage.output_tokens)
