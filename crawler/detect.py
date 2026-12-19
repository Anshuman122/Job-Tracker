"""Find which hiring system (ATS) a careers URL uses, and the company's id on it."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .http import get_text

_BAD_SLUGS = {"embed", "v1", "api", "jobs", "job", "js", "careers", "boards", "posting-api", "job-board"}

PATTERNS: list[tuple[str, re.Pattern]] = [
    ("greenhouse", re.compile(r"greenhouse\.io/embed/job_board(?:/js)?\?for=([A-Za-z0-9_-]+)", re.I)),
    ("greenhouse", re.compile(r"boards-api\.greenhouse\.io/v1/boards/([A-Za-z0-9_-]+)", re.I)),
    ("greenhouse", re.compile(r"(?:job-)?boards(?:\.eu)?\.greenhouse\.io/([A-Za-z0-9_-]+)", re.I)),
    ("lever", re.compile(r"jobs\.(?:eu\.)?lever\.co/([A-Za-z0-9_.-]+)", re.I)),
    ("ashby", re.compile(r"api\.ashbyhq\.com/posting-api/job-board/([A-Za-z0-9_.-]+)", re.I)),
    ("ashby", re.compile(r"jobs\.ashbyhq\.com/([A-Za-z0-9_.%-]+)", re.I)),
    ("smartrecruiters", re.compile(r"(?:jobs|careers)\.smartrecruiters\.com/([A-Za-z0-9_-]+)", re.I)),
    (
        "workday",
        re.compile(r"([a-z0-9-]+\.wd\d+\.myworkdayjobs\.com)/(?:[a-z]{2}-[A-Z]{2}/)?([A-Za-z0-9_-]+)"),
    ),
]


def detect_in_text(text: str) -> tuple[str, str] | None:
    for ats, pattern in PATTERNS:
        for m in pattern.finditer(text):
            if ats == "workday":
                host, site = m.group(1).lower(), m.group(2)
                if site.lower() in {"wday", "job"}:
                    continue
                return ats, f"{host}/{site}"
            slug = m.group(1).strip(".")
            if slug.lower() not in _BAD_SLUGS:
                return ats, slug
    return None


def detect(url: str, fetch_page: bool = True) -> tuple[str, str] | None:
    found = detect_in_text(url)
    if found or not fetch_page:
        return found
    try:
        html = get_text(url, headers={"Accept": "text/html"})
    except Exception:
        return None
    return detect_in_text(html)


class DetectCache:
    """Remembers detection results so we don't re-open career pages every run."""

    RETRY_FAILED_AFTER = timedelta(days=1)

    def __init__(self, path: Path):
        self.path = path
        self.data: dict = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.dirty = False

    def lookup(self, url: str) -> tuple[str, str] | None:
        entry = self.data.get(url)
        if entry and entry.get("ats"):
            return entry["ats"], entry["slug"]
        if entry:
            checked = datetime.fromisoformat(entry["checked"])
            if datetime.now(timezone.utc) - checked < self.RETRY_FAILED_AFTER:
                return None
        found = detect(url)
        self.data[url] = {
            "ats": found[0] if found else None,
            "slug": found[1] if found else None,
            "checked": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        self.dirty = True
        return found

    def save(self) -> None:
        if self.dirty:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(self.data, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
            )
