"""Backend claude-subscription: Claude Code (`claude -p`) con l'account dell'utente.

Il post è testo di sconosciuti, quindi Claude lavora chiuso nella cartella dei media:
può leggere solo quei file e cercare sul web. Niente comandi, niente scritture, niente
impostazioni, plugin o server MCP dell'utente. Senza questi limiti un post potrebbe
convincerlo a leggere il .env e a passarne il contenuto in una ricerca web.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import time
from pathlib import Path

from ..config import CLAUDE_SUBSCRIPTION, Settings
from ..models import PreparedMedia, SavedPost
from .common import instructions, parse_analysis, post_text, with_usage

log = logging.getLogger(__name__)

_TIMEOUT_S = 300
_MAX_ATTEMPTS = 2
_BACKOFF_S = 15
# Hanno la precedenza sul login dell'abbonamento: se presenti si userebbe l'API.
_API_CREDENTIALS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


def build_command(exe: str, model: str) -> list[str]:
    return [
        exe,
        "-p",
        *("--model", model),
        *("--output-format", "json"),
        *("--tools", "Read,WebSearch"),
        *("--allowedTools", "WebSearch"),
        *("--permission-mode", "dontAsk"),
        *("--setting-sources", ""),
        "--strict-mcp-config",
    ]


def _build_prompt(settings: Settings, post: SavedPost, media: PreparedMedia) -> str:
    parts = [instructions(settings)]
    if media.image_paths:
        names = "\n".join(f"- {path.name}" for path in media.image_paths)
        parts.append(f"Per vedere il post leggi con lo strumento Read questi file della cartella corrente:\n{names}")
    return "\n\n".join([*parts, post_text(post, media)])


def _failure(proc: subprocess.CompletedProcess) -> RuntimeError:
    """L'errore di `claude -p --output-format json` sta nello stdout, non nello stderr."""
    try:
        envelope = json.loads(proc.stdout)
        detail = str(envelope.get("result") or envelope.get("api_error_status") or "")
    except (json.JSONDecodeError, AttributeError):
        detail = proc.stdout or ""
    return RuntimeError(f"claude -p fallito (codice {proc.returncode}): {(detail or proc.stderr or '').strip()[:400]}")


def _run_once(command: list[str], prompt: str, cwd: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in _API_CREDENTIALS}
    try:
        proc = subprocess.run(
            command, input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=cwd, env=env, timeout=_TIMEOUT_S
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"claude -p ha superato {_TIMEOUT_S} secondi") from exc
    if proc.returncode != 0:
        raise _failure(proc)
    try:
        envelope = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise _failure(proc) from exc
    if envelope.get("is_error"):
        raise _failure(proc)
    return envelope


def _run_with_retry(command: list[str], prompt: str, cwd: Path) -> dict:
    for attempt in range(1, _MAX_ATTEMPTS):
        try:
            return _run_once(command, prompt, cwd)
        except RuntimeError as exc:
            log.warning("Tentativo %d/%d fallito (%s), riprovo tra %d s", attempt, _MAX_ATTEMPTS, exc, _BACKOFF_S)
            time.sleep(_BACKOFF_S)
    return _run_once(command, prompt, cwd)


def analyze(settings: Settings, post: SavedPost, media: PreparedMedia) -> dict:
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("CLI 'claude' non trovata nel PATH: installa Claude Code e fai il login.")
    command = build_command(exe, settings.analysis_model)
    envelope = _run_with_retry(command, _build_prompt(settings, post, media), post.media_dir)
    usage = envelope.get("usage") or {}
    analysis = parse_analysis(envelope.get("result") or "")
    return with_usage(analysis, CLAUDE_SUBSCRIPTION, usage.get("input_tokens", 0), usage.get("output_tokens", 0))
