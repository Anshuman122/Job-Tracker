"""Public Telegram channels, read from the web preview t.me/s/<channel> (no login, no API key)."""
from __future__ import annotations

import html
from datetime import datetime, timedelta, timezone

from bs4 import BeautifulSoup

from ..http import get_text
from ..matcher import parse_date
from ..models import Job
from . import extract_fields, first_link, group_for

PREVIEW = "https://t.me/s/{channel}"
MAX_PAGES = 3  # 20 messages a page


def parse_page(html_text: str) -> list[dict]:
    """Messages on one preview page, oldest first: {id, channel, text, html, date, url}."""
    soup = BeautifulSoup(html_text, "html.parser")
    out = []
    for msg in soup.select("div.tgme_widget_message[data-post]"):
        channel, _, msg_id = msg["data-post"].partition("/")
        body = msg.select_one("div.tgme_widget_message_text")
        if not body or not msg_id.isdigit():
            continue
        links = [a.get("href", "") for a in body.select("a[href]")]
        for br in body.find_all("br"):
            br.replace_with("\n")
        text = body.get_text()
        when = msg.select_one("a.tgme_widget_message_date time[datetime]") or msg.select_one("time[datetime]")
        out.append(
            {
                "id": int(msg_id),
                "channel": channel,
                "text": text,
                "links": links,
                "date": when["datetime"] if when else None,
                "url": f"https://t.me/{channel}/{msg_id}",
            }
        )
    return out


def message_to_job(m: dict, group: str) -> Job | None:
    text = (m.get("text") or "").strip()
    if len(text) < 20:
        return None
    fields = extract_fields(text)
    apply = next(
        (u for u in m.get("links") or [] if u.startswith("http") and "t.me/" not in u and "telegram.me" not in u),
        None,
    ) or first_link(text, ("t.me/", "telegram.me", "telegram.org"))
    return Job(
        uid=f"telegram:{m['channel'].lower()}/{m['id']}",
        company=fields.get("company") or f"@{m['channel']}",
        title=fields.get("title") or fields.get("headline") or text[:120],
        location=fields.get("location") or "",
        url=html.unescape(apply) if apply else m["url"],  # some channels double-escape "&amp;"
        source="telegram",
        posted_at=m.get("date"),
        group=group,
        post_url=m["url"],
    )


def fetch_channel(channel: str, keep_days: int) -> list[tuple[Job, str]]:
    """(job, full post text) for recent messages of one channel."""
    group = group_for("telegram", channel)
    oldest_wanted = datetime.now(timezone.utc) - timedelta(days=keep_days)
    url = PREVIEW.format(channel=channel)
    messages: dict[int, dict] = {}
    for _ in range(MAX_PAGES):
        page = parse_page(get_text(url, headers={"Accept": "text/html"}))
        if not page:
            break
        for m in page:
            messages[m["id"]] = m
        oldest = parse_date(page[0]["date"])
        if oldest is None or oldest < oldest_wanted:
            break
        url = PREVIEW.format(channel=channel) + f"?before={page[0]['id']}"
    if not messages:
        raise RuntimeError(f"no messages found (channel '{channel}' private, empty or renamed?)")
    out = []
    for m in messages.values():
        posted = parse_date(m["date"])
        if posted is not None and posted < oldest_wanted:
            continue
        job = message_to_job(m, group)
        if job:
            out.append((job, m["text"]))
    return out
