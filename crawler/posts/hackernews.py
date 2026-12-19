"""Hacker News "Ask HN: Who is hiring?" (monthly thread), via the free Algolia HN API.

Each top-level comment is one company's post, usually starting with a header like
"Company | Role | Location | REMOTE".
"""
from __future__ import annotations

import html
import re

from ..http import get_json
from ..models import Job
from . import first_link, group_for

SEARCH = "https://hn.algolia.com/api/v1/search_by_date"
ITEM = "https://hn.algolia.com/api/v1/items/{id}"
_WORK_MODE = re.compile(r"\b(remote|onsite|on-site|on site|hybrid|in[- ]office)\b", re.I)


def latest_thread_id() -> str:
    data = get_json(SEARCH, params={"tags": "story,author_whoishiring", "hitsPerPage": 10})
    for hit in data.get("hits", []):
        if "who is hiring" in (hit.get("title") or "").lower():
            return str(hit["objectID"])
    raise RuntimeError("no 'Who is hiring?' thread found")


def html_to_text(fragment: str) -> str:
    text = re.sub(r"<p>", "\n", fragment or "", flags=re.I)
    text = re.sub(r"<a [^>]*href=\"([^\"]+)\"[^>]*>.*?</a>", r" \1 ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return html.unescape(text).strip()


_CLOSED = re.compile(r"^\W*closed\b|no longer (?:accepting|hiring)|position (?:has been )?filled", re.I)
_LINKISH = re.compile(r"^(?:https?://|www\.)|\.(?:com|io|ai|dev|org|co)/?$", re.I)


def parse_header(header: str, text: str, roles: list[str]) -> dict[str, str] | None:
    """'Company | Role | Location | REMOTE' -> fields. None if the post doesn't use that format."""
    from ..matcher import _has_any

    parts = [p.strip() for p in header.split("|") if p.strip()]
    if len(parts) < 2 or len(header) > 400:
        return None
    company, rest = parts[0], parts[1:]
    title = next((p for p in rest if _has_any(p, roles)), None)
    if title is None:
        # Role not in the header: take the first line of the post that names one.
        line = next((ln for ln in text.splitlines()[1:] if _has_any(ln, roles)), None)
        title = line.strip()[:120] if line else next(
            (p for p in rest if not _WORK_MODE.search(p) and not _LINKISH.search(p)), rest[0]
        )
    location = " | ".join(p for p in rest if p != title and (_WORK_MODE.search(p) or "," in p))
    return {"company": company[:80], "title": title[:140], "location": location[:160]}


def comment_to_job(c: dict, roles: list[str]) -> tuple[Job, str] | None:
    text = html_to_text(c.get("text") or "")
    if len(text) < 30 or not c.get("id") or _CLOSED.search(text[:300]):
        return None
    fields = parse_header(text.splitlines()[0], text, roles)
    if fields is None:
        return None  # free-form chat, replies, or posts without the standard header
    post_url = f"https://news.ycombinator.com/item?id={c['id']}"
    job = Job(
        uid=f"hackernews:{c['id']}",
        company=fields["company"] or (c.get("author") or "HN"),
        title=fields["title"],
        location=fields["location"],
        url=first_link(text, ("news.ycombinator.com",)) or post_url,
        source="hackernews",
        posted_at=c.get("created_at"),
        remote=bool(re.search(r"\bremote\b", fields["location"], re.I)) or None,
        group=group_for("hackernews"),
        post_url=post_url,
    )
    return job, text


def fetch(roles: list[str]) -> list[tuple[Job, str]]:
    thread = get_json(ITEM.format(id=latest_thread_id()), timeout=90)
    out = []
    for c in thread.get("children") or []:
        item = comment_to_job(c, roles)
        if item:
            out.append(item)
    return out
