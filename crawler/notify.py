"""Telegram alerts for new matching jobs. Needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID."""
from __future__ import annotations

import html
import os

import requests

from .models import Job

MAX_JOBS_PER_RUN = 25
TELEGRAM_LIMIT = 3900  # Telegram allows 4096 chars per message


def _line(job: Job) -> str:
    loc = f" — {html.escape(job.location)}" if job.location else ""
    return (
        f"• <b>{html.escape(job.title)}</b> @ {html.escape(job.company)}{loc}\n"
        f'  <a href="{html.escape(job.url, quote=True)}">Apply →</a>'
    )


def build_messages(new_jobs: list[Job], dashboard_url: str | None = None) -> list[str]:
    if not new_jobs:
        return []
    shown = new_jobs[:MAX_JOBS_PER_RUN]
    header = f"🆕 <b>{len(new_jobs)} naye job{'s' if len(new_jobs) != 1 else ''}</b>\n\n"
    footer = ""
    if len(new_jobs) > len(shown):
        footer = f"\n\n…aur {len(new_jobs) - len(shown)} jobs dashboard pe."
    if dashboard_url:
        footer += f'\n\n<a href="{html.escape(dashboard_url, quote=True)}">Dashboard kholo</a>'

    messages, current = [], header
    for job in shown:
        piece = _line(job) + "\n"
        if len(current) + len(piece) > TELEGRAM_LIMIT:
            messages.append(current.rstrip())
            current = ""
        current += piece
    current = (current.rstrip() + footer).strip()
    if current:
        messages.append(current)
    return messages


def send(new_jobs: list[Job]) -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("Telegram: TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID set nahi hai, alert skip.")
        return 0
    sent = 0
    for text in build_messages(new_jobs, os.environ.get("DASHBOARD_URL") or None):
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=30,
        )
        if resp.ok:
            sent += 1
        else:
            print(f"Telegram error {resp.status_code}: {resp.text[:200]}")
    return sent
