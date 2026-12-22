"""Configurazione letta dal file .env.

I valori NON vengono copiati in os.environ: i processi figli (es. la CLI di Claude)
erediterebbero altrimenti password e token che non li riguardano.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
DATA_DIR = ROOT / "data"
MEDIA_DIR = DATA_DIR / "media"
LOGS_DIR = DATA_DIR / "logs"
TG_SESSION_DIR = DATA_DIR / "tg-session"
DB_PATH = DATA_DIR / "state.db"
REPORTS_DIR = ROOT / "reports"

CLAUDE_SUBSCRIPTION = "claude-subscription"
CLAUDE_API = "claude-api"
OPENAI_API = "openai-api"
DEFAULT_MODELS = {
    CLAUDE_SUBSCRIPTION: "claude-sonnet-5-6",
    CLAUDE_API: "claude-sonnet-5-6",
    OPENAI_API: "gpt-6.2-sol",
}
DEFAULT_READER_PROFILE = "una persona curiosa che salva post per approfondirli o usarli nel proprio lavoro"


class ConfigError(RuntimeError):
    """Configurazione mancante o non valida: il messaggio dice come rimediare."""


@dataclass(frozen=True)
class Settings:
    analysis_backend: str
    analysis_model: str
    anthropic_api_key: str
    openai_api_key: str
    reader_profile: str

    tg_api_id: str
    tg_api_hash: str
    tg_inbox_chat: str
    tg_inbox_lookback: int
    max_posts_per_run: int
    max_images_per_post: int

    whisper_model: str
    whisper_device: str

    telegram_bot_token: str
    telegram_chat_id: str

    email_smtp_host: str
    email_smtp_port: int
    email_smtp_user: str
    email_smtp_password: str
    email_from: str
    email_to: str
    email_security: str  # "tls" | "ssl"

    chat_bridge_url: str  # pagina che apre saved-radar:// (vuoto = niente pulsante nella mail)
    chat_lab_dir: str  # cartella in cui si aprono le chat, con le schede dei post


def _positive_int(env: Mapping[str, str], name: str, default: int) -> int:
    raw = env.get(name, "")
    if not raw:
        return default
    if not raw.isdigit() or int(raw) < 1:
        raise ConfigError(f"{name} deve essere un numero intero positivo, non {raw!r}.")
    return int(raw)


def _choice(env: Mapping[str, str], name: str, allowed: tuple[str, ...], default: str) -> str:
    value = (env.get(name) or default).lower()
    if value not in allowed:
        raise ConfigError(f"{name} deve essere uno tra: {', '.join(allowed)} (ora è {value!r}).")
    return value


def read_env(path: Path | None = None) -> dict[str, str]:
    """Ambiente + .env (che ha la precedenza), senza modificare os.environ."""
    file_values = dotenv_values(path or ENV_PATH, interpolate=False)
    merged = {**os.environ, **{k: v or "" for k, v in file_values.items()}}
    return {k: v.strip() for k, v in merged.items()}


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    env = read_env() if env is None else env

    def get(name: str, default: str = "") -> str:
        return env.get(name) or default

    backend = get("ANALYSIS_BACKEND").lower()
    return Settings(
        analysis_backend=backend,
        analysis_model=get("ANALYSIS_MODEL", DEFAULT_MODELS.get(backend, "")),
        anthropic_api_key=get("ANTHROPIC_API_KEY"),
        openai_api_key=get("OPENAI_API_KEY"),
        reader_profile=get("READER_PROFILE", DEFAULT_READER_PROFILE),
        tg_api_id=get("TG_API_ID"),
        tg_api_hash=get("TG_API_HASH"),
        tg_inbox_chat=get("TG_INBOX_CHAT"),
        tg_inbox_lookback=_positive_int(env, "TG_INBOX_LOOKBACK", 300),
        max_posts_per_run=_positive_int(env, "MAX_POSTS_PER_RUN", 20),
        max_images_per_post=_positive_int(env, "MAX_IMAGES_PER_POST", 8),
        whisper_model=get("WHISPER_MODEL", "small"),
        whisper_device=_choice(env, "WHISPER_DEVICE", ("cpu", "cuda"), "cpu"),
        telegram_bot_token=get("TELEGRAM_BOT_TOKEN"),
        telegram_chat_id=get("TELEGRAM_CHAT_ID"),
        email_smtp_host=get("EMAIL_SMTP_HOST"),
        email_smtp_port=_positive_int(env, "EMAIL_SMTP_PORT", 587),
        email_smtp_user=get("EMAIL_SMTP_USER"),
        email_smtp_password=get("EMAIL_SMTP_PASSWORD"),
        email_from=get("EMAIL_FROM"),
        email_to=get("EMAIL_TO"),
        email_security=_choice(env, "EMAIL_SECURITY", ("tls", "ssl"), "tls"),
        chat_bridge_url=get("CHAT_BRIDGE_URL"),
        chat_lab_dir=get("CHAT_LAB_DIR"),
    )


def check_analysis_config(settings: Settings) -> None:
    """Ferma il run prima di scaricare i post se l'analisi non potrebbe funzionare."""
    backend = settings.analysis_backend
    if backend not in DEFAULT_MODELS:
        raise ConfigError(
            "Scegli come analizzare i post: imposta ANALYSIS_BACKEND nel .env a uno tra "
            f"{', '.join(DEFAULT_MODELS)}. Il README spiega le differenze."
        )
    if backend == CLAUDE_API and not settings.anthropic_api_key:
        raise ConfigError("ANALYSIS_BACKEND=claude-api richiede ANTHROPIC_API_KEY nel .env.")
    if backend == OPENAI_API and not settings.openai_api_key:
        raise ConfigError("ANALYSIS_BACKEND=openai-api richiede OPENAI_API_KEY nel .env.")


def ensure_private_data_dir() -> None:
    """data/ contiene la sessione Telegram: su Mac e Linux deve leggerla solo il proprietario."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.chmod(0o700)


def ensure_dirs() -> None:
    ensure_private_data_dir()
    for directory in (MEDIA_DIR, LOGS_DIR, REPORTS_DIR):
        directory.mkdir(parents=True, exist_ok=True)
