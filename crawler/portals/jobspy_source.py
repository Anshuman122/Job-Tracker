"""Search job portals with JobSpy (no login) and turn results into Jobs."""
from __future__ import annotations

import logging
import math
import re
import time
from datetime import date, datetime

from ..experience import apply, from_range_text
from ..models import Job, Profile
from . import group_for

# Seconds to wait between two searches on the same portal. LinkedIn is the strictest.
PAUSE = {"linkedin": 8.0, "glassdoor": 4.0, "indeed": 2.0, "naukri": 3.0, "google": 4.0}


class PortalBlocked(Exception):
    """The portal refused us (HTTP 429 / blocked). Try again next run."""


class _ErrorCapture(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.ERROR)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def _clean(value):
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    try:
        import pandas as pd

        if pd.isna(value):
            return None
    except (ImportError, TypeError, ValueError):
        pass
    return value


def _iso(value) -> str | None:
    value = _clean(value)
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    text = str(value).strip()
    return text or None


def _http(value) -> str | None:
    value = _clean(value)
    return value if isinstance(value, str) and value.startswith(("http://", "https://")) else None


def row_to_job(row: dict, site: str) -> Job | None:
    raw_id = _clean(row.get("id"))
    title = _clean(row.get("title"))
    listing = _http(row.get("job_url"))
    if not raw_id or not title or not listing:
        return None
    remote = _clean(row.get("is_remote"))
    description = _clean(row.get("description"))
    job = Job(
        uid=f"{site}:{raw_id}",
        company=str(_clean(row.get("company")) or "Unknown").strip(),
        title=str(title).strip(),
        location=str(_clean(row.get("location")) or "").strip(),
        # Prefer the company's own apply page when the portal links to it.
        url=_http(row.get("job_url_direct")) or listing,
        source=site,
        posted_at=_iso(row.get("date_posted")),
        remote=bool(remote) if remote is not None else None,
        group=group_for(site),
        text=str(description) if description else None,
    )
    # Naukri states the range itself ("3-6 Yrs"), and also puts it in the job url.
    exp = from_range_text(_clean(row.get("experience_range")))
    if exp is None and site == "naukri":
        m = _NAUKRI_URL_EXP.search(listing)
        exp = from_range_text(f"{m.group(1)}-{m.group(2)} years") if m else None
    if exp:
        apply(job, exp)
    return job


_NAUKRI_URL_EXP = re.compile(r"-(\d{1,2})-to-(\d{1,2})-years?-", re.I)


def _search(site: str, term: str, location: str, profile: Profile, capture: _ErrorCapture) -> list[dict]:
    from jobspy import scrape_jobs  # heavy import (pandas), only when portals run

    p = profile.portals
    kwargs = dict(
        site_name=[site],
        search_term=term,
        location=location,
        results_wanted=p.results_per_search,
        hours_old=p.hours_old,
        country_indeed=p.country,
        linkedin_fetch_description=False,
        verbose=0,  # errors only (we read them to spot blocking)
    )
    if site == "google":
        kwargs["google_search_term"] = f"{term} jobs in {location} since yesterday"
    capture.messages.clear()
    df = scrape_jobs(**kwargs)
    blocked = [m for m in capture.messages if "429" in m or "blocked" in m.lower()]
    if blocked:
        raise PortalBlocked(blocked[0])
    if df is None or df.empty:
        return []
    return df.to_dict(orient="records")


def fetch_site(site: str, profile: Profile) -> list[Job]:
    """All searches (terms x locations) on one portal. Raises if every search failed."""
    capture = _ErrorCapture()
    logger = logging.getLogger("jobspy")
    logger.addHandler(capture)
    jobs: dict[str, Job] = {}
    errors: list[str] = []
    searches = [(t, loc) for loc in profile.portals.locations for t in profile.portal_terms]
    try:
        for i, (term, location) in enumerate(searches):
            if i:
                time.sleep(PAUSE.get(site, 3.0))
            try:
                rows = _search(site, term, location, profile, capture)
            except PortalBlocked as exc:
                # Once blocked, more requests only make it worse: stop this portal for this run.
                errors.append(f"blocked: {exc}")
                break
            except Exception as exc:  # one bad search should not lose the others
                errors.append(f"{term!r}: {type(exc).__name__}: {exc}")
                continue
            for row in rows:
                job = row_to_job(row, site)
                if job and job.uid not in jobs:
                    jobs[job.uid] = job
    finally:
        logger.removeHandler(capture)
    if errors and not jobs:
        raise RuntimeError("; ".join(errors)[:300])
    if errors:
        print(f"    {site}: {len(errors)} search(es) failed: {errors[0][:120]}")
    return list(jobs.values())
