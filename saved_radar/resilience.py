"""Robustezza del run pianificato: attesa della rete, avviso rimandato, log senza segreti.

Al risveglio del PC il job può partire prima del Wi-Fi: senza attesa fallirebbero sia il
run sia gli avvisi di errore, e nessuno ne saprebbe nulla.
"""
from __future__ import annotations

import logging
import re
import socket
import time
from pathlib import Path
from typing import Callable, Iterable

log = logging.getLogger(__name__)

Host = tuple[str, int]

DEFAULT_MAX_WAIT_S = 600.0
DEFAULT_INTERVAL_S = 10.0


def network_available(hosts: Iterable[Host], timeout: float = 5.0) -> bool:
    """True se TUTTI gli host rispondono (DNS + connessione TCP)."""
    for host, port in hosts:
        try:
            with socket.create_connection((host, port), timeout=timeout):
                pass
        except OSError:
            return False
    return True


def wait_for_network(
    hosts: Iterable[Host],
    max_wait_s: float = DEFAULT_MAX_WAIT_S,
    interval_s: float = DEFAULT_INTERVAL_S,
    *,
    check: Callable[[list[Host]], bool] = network_available,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> bool:
    """Aspetta che la rete torni, al massimo `max_wait_s`. True se disponibile."""
    targets = list(hosts)
    deadline = clock() + max_wait_s
    first = True
    while True:
        if check(targets):
            return True
        if first:
            log.warning("Rete non disponibile: attendo fino a %.0f s...", max_wait_s)
            first = False
        if clock() + interval_s > deadline:
            return False
        sleep(interval_s)


# ---------- avviso rimandato ----------

def save_pending_alert(path: Path, text: str) -> None:
    """Salva un avviso che non si è potuto inviare; verrà spedito al run successivo."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fp:
        fp.write(text.strip() + "\n")


def pop_pending_alert(path: Path) -> str:
    """Restituisce gli avvisi in sospeso (vuoto se non ce ne sono) e li cancella."""
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8").strip()
    path.unlink()
    return text


# ---------- log senza segreti ----------

_SECRET_PATTERNS = [
    (re.compile(r"/bot\d{6,}:[A-Za-z0-9_-]{20,}"), "/bot<TOKEN>"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{10,}"), "sk-<KEY>"),
]


def scrub_secrets(text: str) -> str:
    for pattern, repl in _SECRET_PATTERNS:
        text = pattern.sub(repl, text)
    return text


class ScrubbingFormatter(logging.Formatter):
    """Formatter che oscura token e chiavi anche nei traceback."""

    def format(self, record: logging.LogRecord) -> str:
        return scrub_secrets(super().format(record))
