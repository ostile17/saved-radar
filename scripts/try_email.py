"""Prova: invia un'email di test con le impostazioni EMAIL_* del .env.

Uso:  python scripts/try_email.py
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from saved_radar.config import ConfigError, load_settings  # noqa: E402
from saved_radar.deliver import send_email  # noqa: E402


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        settings = load_settings()
    except ConfigError as exc:
        print(exc)
        return 2
    required = {
        "EMAIL_SMTP_HOST": settings.email_smtp_host,
        "EMAIL_SMTP_USER": settings.email_smtp_user,
        "EMAIL_SMTP_PASSWORD": settings.email_smtp_password,
        "EMAIL_TO": settings.email_to,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        print(f"Mancano nel .env: {', '.join(missing)}")
        return 2
    text = "Se leggi questa email, l'invio funziona."
    sent = send_email(settings, "[Saved Radar] email di prova", f"<p>{text}</p>", text)
    print("Inviata: controlla la posta, anche nello spam." if sent else "Invio non riuscito: l'errore è qui sopra.")
    return 0 if sent else 1


if __name__ == "__main__":
    sys.exit(main())
