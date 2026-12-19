"""Remove the same job showing up from several sources.

Rules:
- Career-page jobs are never removed: they are the official source.
- A portal job is removed when the same company + title exists from a career page,
  or from a better-ranked portal.
- Two postings with the same title on the SAME portal are kept (often different cities).
- Hiring posts rank last. Channels repost each other, so among posts only one copy of
  the same company + title, or of the same apply link, is kept.
"""
from __future__ import annotations

import re

from .models import Job
from .portals import PORTAL_SOURCES
from .posts import POST_SOURCES

POST_RANK = 10

_LEGAL = {
    "pvt", "private", "ltd", "limited", "inc", "llc", "llp", "corp", "corporation", "co",
    "company", "group", "plc", "gmbh", "sa", "ag", "bv", "the", "international",
}


def norm_company(name: str) -> str:
    words = re.sub(r"[^a-z0-9]+", " ", (name or "").lower().replace("&", " and ")).split()
    kept = [w for w in words if w not in _LEGAL]
    return " ".join(kept or words)


def norm_title(title: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9+#]+", " ", (title or "").lower()).split())


def key(job: Job) -> str:
    if job.source in POST_SOURCES and job.company.startswith("@"):
        # company unknown (fallback "@channel"): the headline alone is too weak a key
        return f"uid|{job.uid}"
    return f"{norm_company(job.company)}|{norm_title(job.title)}"


def rank(job: Job) -> int:
    """Lower is better. Career pages first, then portals in PORTAL_SOURCES order, then posts."""
    if job.source in PORTAL_SOURCES:
        return 1 + PORTAL_SOURCES.index(job.source)
    if job.source in POST_SOURCES:
        return POST_RANK
    return 0


def _order(job: Job):
    return (rank(job), job.first_seen or "", job.uid)


def dedupe(jobs: list[Job]) -> list[Job]:
    best: dict[str, Job] = {}
    for job in jobs:
        k = key(job)
        cur = best.get(k)
        if cur is None or _order(job) < _order(cur):
            best[k] = job

    kept: set[str] = set()
    for job in jobs:
        winner = best[key(job)]
        if rank(job) == 0:
            kept.add(job.uid)
        elif rank(job) == POST_RANK:
            if winner.uid == job.uid:
                kept.add(job.uid)
        elif job.source == winner.source:
            kept.add(job.uid)

    # A post whose apply link is already on the board (from any source) is a repost.
    seen_links: set[str] = set()
    for job in sorted((j for j in jobs if j.uid in kept), key=_order):
        if rank(job) != POST_RANK:
            seen_links.add(job.url)
        elif job.url != job.post_url:
            if job.url in seen_links:
                kept.discard(job.uid)
            else:
                seen_links.add(job.url)
    return [j for j in jobs if j.uid in kept]
