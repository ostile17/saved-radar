"""Report settimanale: markdown completo, messaggio Telegram ed email."""
from __future__ import annotations

from datetime import datetime
from html import escape
from pathlib import Path

from .config import REPORTS_DIR

APP_NAME = "Saved Radar"
MAX_TELEGRAM_POSTS = 15
MAX_TELEGRAM_SUMMARY_CHARS = 400
MAX_EMAIL_TAGS = 6
TRANSCRIPT_WARNING = "⚠️ Trascrizione non riuscita: analisi basata solo su didascalia e immagine."
_HR = '<hr style="border:none;border-top:1px solid #eee;">'


def iso_week_tag(day: datetime) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def _analysis(item: dict) -> dict:
    return item.get("analysis") or {}


def _title(item: dict) -> str:
    return _analysis(item).get("title") or item.get("shortcode") or "?"


def _owner(item: dict) -> str:
    return item.get("owner_username") or "?"


def _is_ok(item: dict) -> bool:
    return item.get("status") == "ok"


def _transcript_warning(item: dict) -> str:
    return TRANSCRIPT_WARNING if _analysis(item).get("transcript_failed") else ""


def analyzed_line(items: list[dict]) -> str:
    ok = sum(_is_ok(item) for item in items)
    failed = len(items) - ok
    line = f"{ok} post {'analizzato' if ok == 1 else 'analizzati'}"
    return f"{line}, {failed} non {'riuscito' if failed == 1 else 'riusciti'}." if failed else f"{line}."


# ---------- Markdown ----------

def _section(title: str, body: str) -> list[str]:
    return [f"**{title}**", "", body, ""] if body else []


def post_markdown(heading: str, item: dict) -> str:
    """Sezione di un singolo post (report settimanale e schede per le chat)."""
    a = _analysis(item)
    lines = [
        heading,
        "",
        f"**Autore**: @{_owner(item)}  ",
        f"**URL**: {item.get('post_url') or ''}  ",
        f"**Tipo**: {item.get('media_type') or '?'}  ",
    ]
    if a.get("topic_tags"):
        lines.append(f"**Tag**: {' '.join(f'`{tag}`' for tag in a['topic_tags'])}  ")
    if a.get("user_note"):
        lines.append(f"**La tua nota**: {a['user_note']}  ")
    lines.append("")
    if not _is_ok(item):
        return "\n".join([*lines, f"_{item.get('status')}_", ""])

    if _transcript_warning(item):
        lines += [f"> {TRANSCRIPT_WARNING}", ""]
    lines += _section("Riassunto", a.get("summary") or "_(vuoto)_")
    lines += _section("Punti chiave", "\n".join(f"- {point}" for point in a.get("key_points") or []))
    lines += _section("Considerazioni", a.get("considerations") or "")
    lines += _section("Possibili sviluppi", a.get("possible_developments") or "")
    lines += _section("Fonti", "\n".join(f"- [{s['title']}]({s['url']})" for s in a.get("sources") or []))
    return "\n".join(lines)


def build_markdown(week_tag: str, items: list[dict]) -> str:
    lines = [
        f"# Post salvati, report {week_tag}",
        "",
        f"_Generato il {datetime.now():%Y-%m-%d %H:%M}. {analyzed_line(items)}_",
        "",
    ]
    if not items:
        return "\n".join([*lines, "_Nessun nuovo post salvato questa settimana._"])
    lines.append("## Indice")
    lines += [f"{i}. {_title(item)} (@{_owner(item)})" for i, item in enumerate(items, 1)]
    lines.append("")
    for i, item in enumerate(items, 1):
        lines += [post_markdown(f"## {i}. {_title(item)}", item), "---", ""]
    return "\n".join(lines)


def write_report(week_tag: str, content: str) -> Path:
    path = REPORTS_DIR / f"{week_tag}.md"
    path.write_text(content, encoding="utf-8")
    return path


# ---------- Telegram (HTML) ----------

def telegram_summary_text(week_tag: str, items: list[dict], report_path: Path) -> str:
    lines = [
        f"<b>{APP_NAME}, {week_tag}</b>",
        escape(analyzed_line(items)),
        f"Report: <code>{escape(report_path.name)}</code>",
        "",
    ]
    for i, item in enumerate(items[:MAX_TELEGRAM_POSTS], 1):
        body = _analysis(item).get("summary") if _is_ok(item) else item.get("status")
        link = f'<a href="{escape(item.get("post_url") or "")}">{escape(_title(item))}</a>'
        lines += [
            f"<b>{i}. {link}</b> (@{escape(_owner(item))})",
            *filter(None, [_transcript_warning(item)]),
            escape((body or "")[:MAX_TELEGRAM_SUMMARY_CHARS]),
            "",
        ]
    if len(items) > MAX_TELEGRAM_POSTS:
        lines.append(f"… e altri {len(items) - MAX_TELEGRAM_POSTS} nel report completo.")
    return "\n".join(lines)


# ---------- Email (HTML e testo semplice) ----------

def email_subject(week_tag: str, count: int) -> str:
    return f"{APP_NAME}, {week_tag}: {count} post"


def _chat_button(link: str) -> str:
    return (
        f'<p style="margin:16px 0;"><a href="{escape(link)}" '
        'style="display:inline-block;background:#a8472a;color:#ffffff;padding:10px 16px;'
        'border-radius:6px;text-decoration:none;font-weight:600;font-size:14px;">'
        "Apri in Claude Code</a></p>"
    )


def _email_list(title: str, rows: list[str]) -> str:
    return f"<p><strong>{title}</strong></p><ul>{''.join(f'<li>{r}</li>' for r in rows)}</ul>" if rows else ""


def _email_paragraph(title: str, text: str) -> str:
    return f"<p><strong>{title}</strong><br>{escape(text)}</p>" if text else ""


def _email_heading(number: int, item: dict) -> str:
    a = _analysis(item)
    tags = "".join(
        f'<span style="background:#eef;color:#446;padding:2px 6px;border-radius:4px;'
        f'font-size:12px;margin-right:4px;">{escape(tag)}</span>'
        for tag in (a.get("topic_tags") or [])[:MAX_EMAIL_TAGS]
    )
    note = (
        '<p style="background:#fff8e1;padding:6px 10px;border-radius:4px;font-size:13px;">'
        f'<strong>La tua nota:</strong> {escape(a["user_note"])}</p>'
        if a.get("user_note")
        else ""
    )
    return (
        f'<h2 style="margin-bottom:4px;">{number}. <a href="{escape(item.get("post_url") or "")}" '
        f'style="color:#1a1a1a;">{escape(_title(item))}</a></h2>'
        f'<p style="color:#666;margin-top:0;font-size:13px;">@{escape(_owner(item))} · '
        f'{escape(item.get("media_type") or "?")} {tags}</p>{note}'
    )


def _email_warning(text: str) -> str:
    if not text:
        return ""
    return (
        '<p style="background:#fdecea;color:#7a1f14;padding:6px 10px;border-radius:4px;font-size:13px;">'
        f"{escape(text)}</p>"
    )


def _email_post(number: int, item: dict, chat_link: str) -> str:
    a = _analysis(item)
    heading = _email_heading(number, item)
    if not _is_ok(item):
        return f'{heading}<p style="color:#a00;"><em>{escape(item.get("status") or "?")}</em></p>{_HR}'
    sources = [f'<a href="{escape(s["url"])}">{escape(s["title"])}</a>' for s in a.get("sources") or []]
    return "".join(
        [
            heading,
            _email_warning(_transcript_warning(item)),
            f'<p>{escape(a.get("summary") or "")}</p>',
            _email_list("Punti chiave", [escape(point) for point in a.get("key_points") or []]),
            _email_paragraph("Considerazioni", a.get("considerations") or ""),
            _email_paragraph("Possibili sviluppi", a.get("possible_developments") or ""),
            _email_list("Fonti", sources),
            _chat_button(chat_link) if chat_link else "",
            _HR,
        ]
    )


def email_html_body(week_tag: str, items: list[dict], chat_links: dict[str, str] | None = None) -> str:
    links = chat_links or {}
    posts = [_email_post(i, item, links.get(item.get("shortcode") or "", "")) for i, item in enumerate(items, 1)]
    return "".join(
        [
            '<!DOCTYPE html><html lang="it"><head><meta charset="utf-8"></head>',
            '<body style="font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;'
            'max-width:720px;margin:0 auto;color:#1a1a1a;line-height:1.5;">',
            f'<h1 style="margin-bottom:4px;">{APP_NAME}, {week_tag}</h1>',
            f'<p style="color:#666;margin-top:0;">{escape(analyzed_line(items))} '
            "Il report completo è in allegato.</p>",
            _HR,
            *(posts or ["<p><em>Nessun nuovo post salvato questa settimana.</em></p>"]),
            f'<p style="color:#767676;font-size:12px;">Generato il {datetime.now():%Y-%m-%d %H:%M}.</p>',
            "</body></html>",
        ]
    )


def email_text_body(week_tag: str, items: list[dict]) -> str:
    """Versione senza HTML, per i client che non lo mostrano."""
    lines = [f"{APP_NAME}, {week_tag}", f"{analyzed_line(items)} Il report completo è in allegato.", ""]
    for i, item in enumerate(items, 1):
        body = _analysis(item).get("summary") if _is_ok(item) else item.get("status")
        warning = filter(None, [_transcript_warning(item)])
        lines += [f"{i}. {_title(item)} (@{_owner(item)})", item.get("post_url") or "", *warning, body or "", ""]
    return "\n".join(lines)
