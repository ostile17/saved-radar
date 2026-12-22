"""Run settimanale: legge il canale, scarica i post, li analizza e invia il report."""
from __future__ import annotations

import argparse
import logging
import shutil
import sys
from dataclasses import replace
from datetime import datetime
from html import escape

from saved_radar.analysis import analyze_post
from saved_radar.chat_links import prepare_chat_links
from saved_radar.config import DATA_DIR, LOGS_DIR, ConfigError, Settings, check_analysis_config, ensure_dirs, load_settings
from saved_radar.db import STATUS_OK, fetch_week, known_shortcodes, mark_processed
from saved_radar.deliver import send_email, send_telegram
from saved_radar.fetcher import fetch_new_posts
from saved_radar.models import FetchFailure, SavedPost
from saved_radar.report import (
    APP_NAME,
    build_markdown,
    email_html_body,
    email_subject,
    email_text_body,
    iso_week_tag,
    telegram_summary_text,
    write_report,
)
from saved_radar.resilience import ScrubbingFormatter, pop_pending_alert, save_pending_alert, wait_for_network

log = logging.getLogger("run")

PENDING_ALERT_PATH = DATA_DIR / "pending_alert.txt"
TELEGRAM_HOST = ("api.telegram.org", 443)
MAX_ERROR_CHARS = 200

EXIT_OK = 0
EXIT_NOTHING_ANALYZED = 1
EXIT_FETCH_FAILED = 2
EXIT_NO_NETWORK = 3
EXIT_BAD_CONFIG = 4


def setup_logging() -> None:
    ensure_dirs()
    # Il file serve ai run pianificati, che non lasciano traccia di quello che stampano.
    handlers = [logging.StreamHandler(sys.stdout), logging.FileHandler(LOGS_DIR / "run.log", encoding="utf-8")]
    for handler in handlers:
        handler.setFormatter(ScrubbingFormatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=handlers)


def notify(settings: Settings, subject: str, text: str) -> bool:
    """Avviso su Telegram ed email, provando sempre entrambi. True se almeno uno è partito."""
    body = escape(text)
    sent = False
    try:
        sent = send_telegram(settings, f"⚠️ {body}")
    except Exception as exc:
        log.error("Avviso Telegram fallito: %s", exc)
    try:
        sent = send_email(settings, f"[{APP_NAME}] {subject}", f"<p>{body}</p>", text) or sent
    except Exception as exc:
        log.error("Avviso email fallito: %s", exc)
    return sent


def record_download_failure(failure: FetchFailure, week_tag: str) -> None:
    """Il post compare nel report come errore e viene ritentato nei run successivi."""
    mark_processed(
        shortcode=failure.item.shortcode,
        owner_username=None,
        post_url=failure.item.url,
        media_type="?",
        posted_at=None,
        status=f"Download non riuscito: {failure.error[:MAX_ERROR_CHARS]}",
        analysis={"user_note": failure.item.note} if failure.item.note else None,
        report_week=week_tag,
    )


def analyze_and_record(settings: Settings, post: SavedPost, week_tag: str) -> bool:
    log.info("Analisi di %s (@%s, %s)", post.shortcode, post.owner_username, post.media_type)
    note = {"user_note": post.note} if post.note else {}
    try:
        analysis, status = {**analyze_post(settings, post), **note}, STATUS_OK
    except Exception as exc:  # un post difficile non deve fermare gli altri
        log.error("Analisi fallita per %s: %s", post.shortcode, exc)
        analysis, status = note, f"Analisi non riuscita: {str(exc)[:MAX_ERROR_CHARS]}"
    finally:
        shutil.rmtree(post.media_dir, ignore_errors=True)  # in caso di nuovo tentativo si riscarica
    mark_processed(
        shortcode=post.shortcode,
        owner_username=post.owner_username,
        post_url=post.url,
        media_type=post.media_type,
        posted_at=post.posted_at,
        status=status,
        analysis=analysis or None,
        report_week=week_tag,
    )
    return status == STATUS_OK


def deliver_report(settings: Settings, week_tag: str) -> None:
    items = fetch_week(week_tag)
    report_path = write_report(week_tag, build_markdown(week_tag, items))
    log.info("Report scritto: %s", report_path)
    try:
        send_telegram(settings, telegram_summary_text(week_tag, items, report_path), report_path)
    except Exception as exc:
        log.error("Invio Telegram fallito: %s", exc)

    chat_links: dict[str, str] = {}
    try:
        chat_links = prepare_chat_links(settings.chat_bridge_url, settings.chat_lab_dir, week_tag, items)
    except Exception as exc:  # la mail parte comunque, senza pulsanti
        log.error("Schede per le chat non create: %s", exc)
    try:
        html = email_html_body(week_tag, items, chat_links)
        send_email(settings, email_subject(week_tag, len(items)), html, email_text_body(week_tag, items), report_path)
    except Exception as exc:
        log.error("Invio email fallito: %s", exc)


def wait_until_online(settings: Settings, week_tag: str) -> bool:
    """Al risveglio del PC il job può partire prima che la rete sia tornata."""
    if not wait_for_network([TELEGRAM_HOST]):
        message = (
            f"{week_tag}: rete assente all'avvio, nessuna analisi eseguita. "
            "I post restano nel canale: rilancia run.py o aspetta il prossimo run."
        )
        log.error(message)
        save_pending_alert(PENDING_ALERT_PATH, message)
        return False
    pending = pop_pending_alert(PENDING_ALERT_PATH)
    if pending and not notify(settings, "run precedente non eseguito", pending):
        save_pending_alert(PENDING_ALERT_PATH, pending)
    return True


def run(settings: Settings, week_tag: str) -> int:
    if not wait_until_online(settings, week_tag):
        return EXIT_NO_NETWORK
    try:
        check_analysis_config(settings)
    except ConfigError as exc:
        log.error("%s", exc)
        notify(settings, "configurazione da completare", str(exc))
        return EXIT_BAD_CONFIG
    try:
        posts, failures = fetch_new_posts(settings, known_shortcodes())
    except Exception as exc:
        log.exception("Lettura del canale Telegram fallita")
        notify(settings, "lettura del canale fallita", f"{week_tag}: {exc} Dettagli in data/logs/run.log.")
        return EXIT_FETCH_FAILED
    log.info("Post scaricati: %d, download falliti: %d", len(posts), len(failures))

    for failure in failures:
        record_download_failure(failure, week_tag)
    analyzed = [analyze_and_record(settings, post, week_tag) for post in posts]

    if (posts or failures) and not any(analyzed):
        links = "\n".join([*(f.item.url for f in failures), *(p.url for p in posts)])
        text = f"{week_tag}: nessun post analizzato. Verranno ritentati al prossimo run.\n{links}"
        log.error(text)
        notify(settings, "nessun post analizzato", text)
        return EXIT_NOTHING_ANALYZED
    deliver_report(settings, week_tag)
    return EXIT_OK


def main() -> int:
    parser = argparse.ArgumentParser(description="Analizza i nuovi post salvati e invia il report.")
    parser.add_argument("--max-posts", type=int, help="tetto di post per questo run, per smaltire un arretrato")
    args = parser.parse_args()
    if args.max_posts is not None and args.max_posts < 1:
        parser.error("--max-posts deve essere almeno 1")

    setup_logging()
    week_tag = iso_week_tag(datetime.now())
    log.info("=== %s, %s ===", APP_NAME, week_tag)
    try:
        settings = load_settings()
    except ConfigError as exc:
        log.error("%s", exc)
        return EXIT_BAD_CONFIG
    if args.max_posts:
        settings = replace(settings, max_posts_per_run=args.max_posts)
    code = run(settings, week_tag)
    log.info("Fine (codice %d)", code)
    return code


if __name__ == "__main__":
    sys.exit(main())
