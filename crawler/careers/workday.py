"""Workday career sites (<tenant>.wdN.myworkdayjobs.com/<site>).

Workday pages load jobs from a JSON endpoint:
    POST https://<host>/wday/cxs/<tenant>/<site>/jobs
We search it with the profile's terms, since big tenants list thousands of jobs.
slug format: "<host>/<site>", e.g. "nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite".
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from ..http import get_json, post_json
from ..matcher import title_matches
from ..models import Company, Job, Profile

PAGE = 20  # Workday rejects bigger pages
MAX_PAGES_PER_TERM = 5
_MULTI_LOC = re.compile(r"^\d+\s+Locations?$", re.I)


def split_slug(slug: str) -> tuple[str, str, str]:
    host, _, site = slug.partition("/")
    if not host or not site:
        raise ValueError(f"Workday slug must look like '<host>/<site>', got {slug!r}")
    tenant = host.split(".")[0]
    return host, tenant, site


def parse_posted_on(text: str | None, today: datetime | None = None) -> str | None:
    """'Posted Today' / 'Posted Yesterday' / 'Posted 5 Days Ago' / 'Posted 30+ Days Ago' -> ISO date."""
    if not text:
        return None
    today = today or datetime.now(timezone.utc)
    t = text.lower()
    if "today" in t:
        days = 0
    elif "yesterday" in t:
        days = 1
    else:
        m = re.search(r"(\d+)\+?\s*day", t)
        if not m:
            return None
        days = int(m.group(1))
    return (today - timedelta(days=days)).date().isoformat()


def _details(base: str, path: str) -> dict:
    try:
        return get_json(base + path).get("jobPostingInfo") or {}
    except Exception:
        return {}


def fetch(company: Company, profile: Profile) -> list[Job]:
    host, tenant, site = split_slug(company.slug)
    base = f"https://{host}/wday/cxs/{tenant}/{site}"
    seen: dict[str, Job] = {}
    for term in profile.terms or [""]:
        for page in range(MAX_PAGES_PER_TERM):
            data = post_json(
                base + "/jobs",
                {"appliedFacets": {}, "limit": PAGE, "offset": page * PAGE, "searchText": term},
            )
            postings = data.get("jobPostings") or []
            for p in postings:
                path = p.get("externalPath") or ""
                if not path:
                    continue
                req_id = (p.get("bulletFields") or [path])[0]
                if req_id in seen:
                    continue
                title = (p.get("title") or "").strip()
                location = p.get("locationsText") or ""
                if _MULTI_LOC.match(location) and title_matches(profile, title):
                    info = _details(base, path)
                    locs = [info.get("location")] + list(info.get("additionalLocations") or [])
                    location = " | ".join(x for x in locs if x) or location
                seen[req_id] = Job(
                    uid=f"workday:{tenant}:{req_id}",
                    company=company.name,
                    title=title,
                    location=location,
                    url=f"https://{host}/{site}{path}",
                    source="workday",
                    posted_at=parse_posted_on(p.get("postedOn")),
                    remote=("remote" in location.lower()) or None,
                )
            if len(postings) < PAGE:
                break
    return list(seen.values())


def description(company: Company, job: Job) -> str:
    """The job's full text, from its detail endpoint. Used to read the experience it asks for."""
    from ..experience import strip_html

    host, tenant, site = split_slug(company.slug)
    prefix = f"https://{host}/{site}"
    if not job.url.startswith(prefix):
        raise ValueError(f"unexpected Workday job url {job.url}")
    info = get_json(f"https://{host}/wday/cxs/{tenant}/{site}" + job.url[len(prefix):]).get("jobPostingInfo") or {}
    return strip_html(info.get("jobDescription"))
