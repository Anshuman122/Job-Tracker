"""Remove the same job showing up from several sources.

Rules:
- Career-page jobs are never removed: they are the official source.
- A portal job is removed when the same company + title exists from a career page,
  or from a better-ranked portal.
- Two postings with the same title on the SAME source are kept (often different cities).
"""
from __future__ import annotations

import re

from .models import Job
from .portals import PORTAL_SOURCES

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
    return f"{norm_company(job.company)}|{norm_title(job.title)}"


def rank(job: Job) -> int:
    """Lower is better. Career pages first, then portals in PORTAL_SOURCES order."""
    if job.source in PORTAL_SOURCES:
        return 1 + PORTAL_SOURCES.index(job.source)
    return 0


def dedupe(jobs: list[Job]) -> list[Job]:
    best: dict[str, Job] = {}
    for job in jobs:
        k = key(job)
        cur = best.get(k)
        if cur is None or (rank(job), job.first_seen or "") < (rank(cur), cur.first_seen or ""):
            best[k] = job
    out = []
    for job in jobs:
        winner = best[key(job)]
        if rank(job) == 0 or job.source == winner.source:
            out.append(job)
    return out
