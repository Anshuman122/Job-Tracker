"""Decides whether a job fits the profile: title, location and age."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from functools import lru_cache

from .models import Job, Profile

_GENERIC_REMOTE_WORDS = re.compile(
    r"\b(remote|anywhere|worldwide|global|work from home|wfh|fully|first|only)\b", re.I
)


@lru_cache(maxsize=512)
def _phrase_re(phrase: str) -> re.Pattern:
    words = [re.escape(w) for w in phrase.strip().split()]
    return re.compile(r"(?<![a-z0-9])" + r"[\s\-/]+".join(words) + r"(?![a-z0-9])", re.I)


def _has_any(text: str, phrases: list[str]) -> bool:
    return any(p.strip() and _phrase_re(p).search(text) for p in phrases)


def title_matches(profile: Profile, title: str) -> bool:
    if not title:
        return False
    if profile.roles and not _has_any(title, profile.roles):
        return False
    return not _has_any(title, profile.exclude)


def _is_generic_remote(location: str) -> bool:
    """'Remote', 'Remote / Anywhere' -> True; 'Remote - US' -> False."""
    leftover = _GENERIC_REMOTE_WORDS.sub(" ", location)
    leftover = re.sub(r"[\s,;:|/()\-–]+", "", leftover)
    return leftover == ""


def location_matches(profile: Profile, job: Job) -> bool:
    loc = (job.location or "").strip()
    if not profile.locations:
        return True
    if not loc:
        # Unknown location: show it rather than silently miss it.
        return True
    if _has_any(loc, profile.locations):
        return True
    looks_remote = bool(job.remote) or bool(re.search(r"\bremote\b", loc, re.I))
    return profile.remote_ok and looks_remote and _is_generic_remote(loc)


def parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def age_ok(profile: Profile, job: Job, now: datetime | None = None) -> bool:
    if not profile.max_age_days:
        return True
    posted = parse_date(job.posted_at)
    if posted is None:
        return True
    now = now or datetime.now(timezone.utc)
    return (now - posted).days <= profile.max_age_days


def matches(profile: Profile, job: Job, now: datetime | None = None) -> bool:
    return title_matches(profile, job.title) and location_matches(profile, job) and age_ok(profile, job, now)
