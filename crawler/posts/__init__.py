"""Hiring posts: free-text job posts from Telegram channels and Hacker News.

Posts have no fixed fields, so we pull company / role / location out of the text
when the post spells them out ("Role: ...", "X is hiring for ...") and fall back to
the post's first line. A post matches when the role appears anywhere in it.
"""
from __future__ import annotations

import html
import re

from ..matcher import _has_any, age_ok, location_matches
from ..models import Job, Profile

POST_SOURCES = ("telegram", "hackernews")


def group_for(source: str, name: str | None = None) -> str:
    return f"posts:{source}:{name}" if name else f"posts:{source}"


def is_post_group(group: str) -> bool:
    return group.startswith("posts:")


_LEAD = re.compile(r"^[^\w(]+", re.UNICODE)  # emojis, bullets, dashes before the text
_FIELDS = {
    "company": re.compile(r"^(?:company|company\s*name|organi[sz]ation|employer)\s*[:\-–]\s*(.+)$", re.I),
    "title": re.compile(
        r"^(?:role|roles|position|positions|designation|job\s*title|job\s*role|job\s*profile|profile|post|opening)"
        r"\s*(?:name)?\s*[:\-–]\s*(.+)$",
        re.I,
    ),
    "location": re.compile(r"^(?:job\s*|work\s*)?locations?\s*[:\-–]\s*(.+)$", re.I),
}
_HIRING = [
    # "Pluang is hiring for SDE 1 role"
    re.compile(r"^(?P<company>[^\n:|]{2,60}?)\s+(?:is|are)\s+hiring(?:\s+for)?(?:\s+the)?(?:\s+role\s+of)?\s*(?P<title>[^\n]{0,120})$", re.I),
    # "Software Engineer - Backend Hiring At Micro1 AI"
    re.compile(r"^(?P<title>[^\n]{3,120}?)\s+hiring\s+at\s+(?P<company>[^\n]{2,60})$", re.I),
    # "Hiring: Backend Developer at Acme"
    re.compile(r"^hiring\s*[:\-–]?\s*(?P<title>[^\n]{3,120}?)\s+at\s+(?P<company>[^\n]{2,60})$", re.I),
]
_ROLE_SUFFIX = re.compile(r"\s*(?:roles?|positions?|openings?)\s*[.!]*$", re.I)
_URL = re.compile(r"https?://[^\s<>\"')\]]+")


def clean_lines(text: str) -> list[str]:
    lines = []
    for raw in html.unescape(text or "").splitlines():
        line = _LEAD.sub("", raw.strip()).strip()
        if line:
            lines.append(line)
    return lines


def _tidy(value: str, limit: int = 120) -> str:
    value = re.sub(r"\s+", " ", value).strip(" .,:;-–|*")
    return value[:limit].rstrip()


def extract_fields(text: str) -> dict[str, str]:
    """Best-effort company / title / location from a free-text post."""
    lines = clean_lines(text)
    found: dict[str, str] = {}
    for line in lines[:25]:
        for key, pattern in _FIELDS.items():
            if key not in found:
                m = pattern.match(line)
                if m and m.group(1).strip():
                    found[key] = _tidy(m.group(1))
    for line in lines[:3]:
        for pattern in _HIRING:
            m = pattern.match(line)
            if m:
                if "company" not in found and m.group("company").strip():
                    found["company"] = _tidy(m.group("company"), 60)
                title = _ROLE_SUFFIX.sub("", m.group("title") or "")
                if "title" not in found and title.strip():
                    found["title"] = _tidy(title)
                break
    # A short first line with no colon is usually the company name ("📌Siemens").
    if "company" not in found and lines and len(lines[0]) <= 40 and ":" not in lines[0] and len(lines) > 1:
        if any(_FIELDS["title"].match(x) for x in lines[1:4]):
            found["company"] = _tidy(lines[0], 60)
    found["headline"] = _tidy(lines[0], 140) if lines else ""
    return found


def first_link(text: str, skip_hosts: tuple[str, ...]) -> str | None:
    for url in _URL.findall(html.unescape(text or "")):
        url = url.rstrip(".,;")
        if not any(h in url.lower() for h in skip_hosts):
            return url
    return None


_REGIONS = r"(?:us|usa|u\.s\.?|uk|eu|europe|canada|americas?|emea|latam|north america)"
_OTHER_COUNTRY_ONLY = re.compile(
    rf"\b{_REGIONS}\b[^\n|]{{0,20}}\bonly\b"                         # "US only", "EU timezones only"
    rf"|\bonly\b[^\n|]{{0,20}}\b{_REGIONS}\b"                        # "only US residents"
    rf"|\b{_REGIONS}[\s-]+(?:remote|based|citizens?|residents?)\b"  # "US remote", "US-based"
    rf"|\bremote\s*[(\-–:,]\s*{_REGIONS}\b",                         # "Remote (US)", "Remote - EU"
    re.I,
)


def post_matches(profile: Profile, job: Job, text: str) -> bool:
    if profile.roles and not (_has_any(job.title, profile.roles) or _has_any(text, profile.roles)):
        return False
    if _has_any(job.title, profile.exclude):
        return False
    if not age_ok(profile, job):
        return False
    if job.location:
        return location_matches(profile, job)
    if not profile.locations or _has_any(text, profile.locations):
        return True
    if _OTHER_COUNTRY_ONLY.search(text):
        return False
    if re.search(r"\bremote\b", text, re.I):
        return profile.remote_ok
    return True  # no location info at all: show it rather than miss it
