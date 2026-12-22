"""Collega il canale Telegram da cui leggere i post (una volta sola, interattivo).

1. Chiede api_id e api_hash (https://my.telegram.org, "API development tools") e li salva nel .env.
2. Fa il login al TUO account Telegram. La sessione resta in data/tg-session/:
   dà accesso all'account, quindi non va mai condivisa.
3. Ti fa scegliere il canale privato e salva TG_INBOX_CHAT nel .env.

Uso:  python scripts/setup_telegram_inbox.py
"""
from __future__ import annotations

import getpass
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from saved_radar.config import ENV_PATH, TG_SESSION_DIR, load_settings  # noqa: E402
from saved_radar.inbox import make_client, message_links  # noqa: E402

API_HASH_CHARS = 32


def upsert_env(path: Path, key: str, value: str) -> None:
    """Imposta KEY=value nel .env, sostituendo la riga esistente o aggiungendola."""
    lines = path.read_text(encoding="utf-8").splitlines()
    new_line = f"{key}={value}"
    is_key = [line.split("=", 1)[0].strip() == key for line in lines]
    updated = [new_line if match else line for line, match in zip(lines, is_key)]
    path.write_text("\n".join(updated if any(is_key) else [*lines, new_line]) + "\n", encoding="utf-8")


def ensure_env_file() -> None:
    if not ENV_PATH.exists():
        shutil.copyfile(ROOT / ".env.example", ENV_PATH)
    ENV_PATH.chmod(0o600)  # su Mac e Linux: leggibile solo dal proprietario


def ensure_api_credentials() -> None:
    settings = load_settings()
    if settings.tg_api_id and settings.tg_api_hash:
        return
    print("Servono api_id e api_hash della tua app Telegram.")
    print("Li trovi su https://my.telegram.org, 'API development tools' (crea un'app, nome a piacere).")
    api_id = input("api_id (solo numeri): ").strip()
    if not api_id.isdigit():
        sys.exit("api_id non valido: deve essere un numero.")
    api_hash = getpass.getpass("api_hash (non viene mostrato): ").strip()
    if len(api_hash) != API_HASH_CHARS or not api_hash.isalnum():
        sys.exit(f"api_hash non valido: deve avere {API_HASH_CHARS} lettere e cifre.")
    upsert_env(ENV_PATH, "TG_API_ID", api_id)
    upsert_env(ENV_PATH, "TG_API_HASH", api_hash)
    print("Salvati nel .env.\n")


def choose_inbox(client) -> tuple[int, str]:
    dialogs = [d for d in client.get_dialogs() if d.is_channel or d.is_group]
    if not dialogs:
        sys.exit("Nessun canale trovato: crea prima il canale privato in Telegram e riprova.")
    print("\nCanali e gruppi del tuo account:")
    for i, dialog in enumerate(dialogs, 1):
        print(f"  {i:>3}. {dialog.name}  ({'gruppo' if dialog.is_group else 'canale'})")
    choice = input("\nNumero del canale in cui condividi i post: ").strip()
    if not choice.isdigit() or not 1 <= int(choice) <= len(dialogs):
        sys.exit("Scelta non valida.")
    chosen = dialogs[int(choice) - 1]
    return chosen.id, chosen.name


def main() -> None:
    ensure_env_file()
    ensure_api_credentials()
    settings = load_settings()
    client = make_client(settings)
    client.start(
        phone=lambda: input("Numero di telefono del tuo Telegram (es. +39...): ").strip(),
        password=lambda: getpass.getpass("Password della verifica in due passaggi: "),
    )
    try:
        print("\nLogin riuscito.")
        chat_id, name = choose_inbox(client)
        upsert_env(ENV_PATH, "TG_INBOX_CHAT", str(chat_id))
        links = sum(len(message_links(m)[0]) for m in client.iter_messages(chat_id, limit=settings.tg_inbox_lookback))
        print(f"Canale impostato: '{name}'. Link a post trovati: {links}.")
    finally:
        client.disconnect()
    print(f"\nFatto. La sessione è in {TG_SESSION_DIR}: non condividerla con nessuno.")


if __name__ == "__main__":
    main()
