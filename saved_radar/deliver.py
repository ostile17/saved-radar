"""Invio del report su Telegram (bot) ed email (SMTP). I canali non configurati si saltano."""
from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

import requests

from .config import Settings

log = logging.getLogger(__name__)

TELEGRAM_MAX_CHARS = 4000  # il limite è 4096
_TIMEOUT_S = 60


# ---------- Telegram ----------

def split_text(text: str, max_chars: int) -> list[str]:
    """Divide il testo in blocchi, senza spezzare le righe (e quindi i tag HTML)."""
    chunks: list[str] = []
    current = ""
    for line in text.split("\n"):
        candidate = f"{current}\n{line}" if current else line
        if len(candidate) > max_chars and current:
            chunks.append(current)
            candidate = line
        current = candidate
    return [*chunks, current] if current else chunks


def send_telegram(settings: Settings, text: str, report_path: Path | None = None) -> bool:
    """True se il messaggio è partito. `text` è HTML di Telegram."""
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        log.info("Telegram non configurato: salto.")
        return False
    base = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
    for chunk in split_text(text, TELEGRAM_MAX_CHARS):
        response = requests.post(
            f"{base}/sendMessage",
            data={
                "chat_id": settings.telegram_chat_id,
                "text": chunk,
                "parse_mode": "HTML",
                "disable_web_page_preview": "true",
            },
            timeout=_TIMEOUT_S,
        )
        if not response.ok:
            log.error("Telegram ha rifiutato il messaggio: %s %s", response.status_code, response.text[:200])
            return False
    if report_path is None:
        return True
    with report_path.open("rb") as report:
        response = requests.post(
            f"{base}/sendDocument",
            data={"chat_id": settings.telegram_chat_id},
            files={"document": (report_path.name, report, "text/markdown")},
            timeout=_TIMEOUT_S,
        )
    if not response.ok:
        log.error("Telegram ha rifiutato l'allegato: %s %s", response.status_code, response.text[:200])
    return response.ok


# ---------- Email ----------

def build_email(settings: Settings, subject: str, html: str, text: str, report_path: Path | None) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.email_from or settings.email_smtp_user
    message["To"] = ", ".join(a.strip() for a in settings.email_to.split(",") if a.strip())
    message.set_content(text)
    message.add_alternative(html, subtype="html")
    if report_path is not None:
        message.add_attachment(
            report_path.read_bytes(), maintype="text", subtype="markdown", filename=report_path.name
        )
    return message


def _connect(settings: Settings) -> smtplib.SMTP:
    address = (settings.email_smtp_host, settings.email_smtp_port)
    context = ssl.create_default_context()
    if settings.email_security == "ssl":
        return smtplib.SMTP_SSL(*address, context=context, timeout=_TIMEOUT_S)
    smtp = smtplib.SMTP(*address, timeout=_TIMEOUT_S)
    smtp.starttls(context=context)
    return smtp


def send_email(settings: Settings, subject: str, html: str, text: str, report_path: Path | None = None) -> bool:
    """True se il server ha accettato l'email."""
    if not (settings.email_smtp_host and settings.email_smtp_user and settings.email_to):
        log.info("Email non configurata: salto.")
        return False
    message = build_email(settings, subject, html, text, report_path)
    try:
        with _connect(settings) as smtp:
            smtp.login(settings.email_smtp_user, settings.email_smtp_password)
            smtp.send_message(message)
    except (smtplib.SMTPException, OSError) as exc:
        log.error("Invio email fallito: %s", exc)
        return False
    log.info("Email inviata.")
    return True
