"""Legge i link condivisi nel canale Telegram privato dell'utente.

Perché un canale e non un bot: l'API dei bot conserva i messaggi non letti solo
24 ore e non dà accesso allo storico. Un canale sì, quindi il PC può restare
spento giorni senza perdere link.

ATTENZIONE: la sessione in data/tg-session/ dà accesso all'account Telegram.
Non va mai condivisa né committata (è in .gitignore).
"""
from __future__ import annotations

import logging
import re

from telethon.sync import TelegramClient

from .config import TG_SESSION_DIR, ConfigError, Settings, ensure_private_data_dir
from .models import InboxItem

log = logging.getLogger(__name__)

SETUP_HINT = "Esegui: python scripts/setup_telegram_inbox.py"

# instagram.com/p/<code>, /reel/<code>, /reels/<code>, /tv/<code>, anche con
# /<username>/ davanti e con parametri di tracciamento (?igsh=...) dietro.
_POST_LINK_RE = re.compile(
    r"https?://(?:www\.)?instagram\.com/(?:[A-Za-z0-9_.]+/)?(?:p|reels?|tv)/([A-Za-z0-9_-]+)[^\s]*",
    re.IGNORECASE,
)
_MAX_CODE_CHARS = 64  # il codice diventa nome di cartella e di scheda


def canonical_url(shortcode: str) -> str:
    return f"https://www.instagram.com/p/{shortcode}/"


def parse_message(text: str, extra_urls: list[str] | None = None) -> tuple[list[str], str]:
    """Estrae (codici dei post, nota) da un messaggio: la nota è il testo senza i link.

    `extra_urls` sono i link nascosti dietro testo (entità Telegram con URL).
    """
    text = text or ""
    found = [m.group(1) for source in [text, *(extra_urls or [])] for m in _POST_LINK_RE.finditer(source)]
    codes = [code for code in dict.fromkeys(found) if len(code) <= _MAX_CODE_CHARS]
    return codes, " ".join(_POST_LINK_RE.sub(" ", text).split())


def message_links(msg) -> tuple[list[str], str]:
    hidden = [e.url for e in (msg.entities or []) if getattr(e, "url", None)]
    return parse_message(msg.message or "", hidden)


def make_client(settings: Settings) -> TelegramClient:
    if not settings.tg_api_id.isdigit() or not settings.tg_api_hash:
        raise ConfigError(f"TG_API_ID / TG_API_HASH mancanti o non validi nel .env. {SETUP_HINT}")
    ensure_private_data_dir()
    TG_SESSION_DIR.mkdir(exist_ok=True)
    return TelegramClient(str(TG_SESSION_DIR / "inbox"), int(settings.tg_api_id), settings.tg_api_hash)


def _resolve_inbox(client: TelegramClient, chat_id: int):
    try:
        return client.get_entity(chat_id)
    except ValueError:
        client.get_dialogs()  # entità non in cache nella sessione: la lista chat la ricarica
        return client.get_entity(chat_id)


def read_inbox(settings: Settings, known: set[str]) -> list[InboxItem]:
    """Link del canale non ancora elaborati, dal più vecchio al più recente."""
    if not settings.tg_inbox_chat:
        raise ConfigError(f"TG_INBOX_CHAT mancante nel .env. {SETUP_HINT}")

    client = make_client(settings)
    client.connect()
    pending: dict[str, InboxItem] = {}
    try:
        if not client.is_user_authorized():
            raise ConfigError(f"Sessione Telegram non autorizzata o scaduta. {SETUP_HINT}")
        inbox = _resolve_inbox(client, int(settings.tg_inbox_chat))
        for msg in client.iter_messages(inbox, limit=settings.tg_inbox_lookback):
            codes, note = message_links(msg)
            for code in codes:
                if code not in known and code not in pending:
                    pending[code] = InboxItem(code, canonical_url(code), note, msg.id, msg.date)
    finally:
        client.disconnect()

    log.info("Canale Telegram: %d link nuovi da elaborare", len(pending))
    return list(reversed(pending.values()))  # i più vecchi per primi: smaltisce l'arretrato in ordine
