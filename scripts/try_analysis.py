"""Prova: analizza il post più vecchio del canale e stampa il risultato.

Non invia nulla e non segna il post come elaborato.
Uso:  python scripts/try_analysis.py
"""
from __future__ import annotations

import json
import logging
import shutil
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from saved_radar.analysis import analyze_post  # noqa: E402
from saved_radar.config import ConfigError, check_analysis_config, load_settings  # noqa: E402
from saved_radar.fetcher import fetch_new_posts  # noqa: E402


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    try:
        settings = replace(load_settings(), max_posts_per_run=1)
        check_analysis_config(settings)
        posts, failures = fetch_new_posts(settings, known=set())
    except ConfigError as exc:
        print(f"Configurazione da completare: {exc}")
        return 2
    if failures:
        print(f"Download non riuscito per {failures[0].item.url}: {failures[0].error}")
        return 1
    if not posts:
        print("Nessun post nel canale: condividine uno e riprova.")
        return 0
    try:
        print(json.dumps(analyze_post(settings, posts[0]), indent=2, ensure_ascii=False))
    finally:
        shutil.rmtree(posts[0].media_dir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
