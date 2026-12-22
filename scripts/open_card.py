"""Gestore di `saved-radar://` (registrato da scripts/register_chat_link.ps1)."""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from saved_radar.chat_opener import (  # noqa: E402
    claude_url,
    find_claude_exe,
    parse_link,
    profile_command,
    profile_env,
)


def open_card(link: str) -> None:
    # Il .env non va copiato nell'ambiente: Claude, avviato da qui, erediterebbe password e token.
    env_file = dotenv_values(ROOT / ".env", interpolate=False)
    lab_dir = (env_file.get("CHAT_LAB_DIR") or "").strip()
    profile_dir = (env_file.get("CHAT_CLAUDE_PROFILE_DIR") or "").strip()
    if not lab_dir:
        raise ValueError("CHAT_LAB_DIR non è impostato nel file .env.")
    url = claude_url(Path(lab_dir), parse_link(link))
    if not profile_dir:
        os.startfile(url)  # istanza principale
        return
    profile = Path(profile_dir)
    if not profile.is_dir():
        raise FileNotFoundError(f"Profilo di Claude non trovato:\n{profile}")
    command = profile_command(find_claude_exe(os.environ), profile, url)
    subprocess.Popen(command, env=profile_env(profile, os.environ), close_fds=True)


def main() -> int:
    try:
        open_card(sys.argv[1] if len(sys.argv) > 1 else "")
    except Exception as exc:  # pythonw non ha una console: l'errore va mostrato
        ctypes.windll.user32.MessageBoxW(None, str(exc), "Saved Radar", 0x30)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
