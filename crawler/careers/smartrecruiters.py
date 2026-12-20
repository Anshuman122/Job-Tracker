"""SmartRecruiters public postings API, searched with the profile's terms.

Big companies list thousands of jobs here, so we search for each role instead of
downloading everything.
"""
from __future__ import annotations

from ..experience import apply, from_level
from ..http import get_json
from ..models import Company, Job, Profile

API = "https://api.smartrecruiters.com/v1/companies/{slug}/postings"
PAGE = 100
MAX_PAGES_PER_TERM = 3


def fetch(company: Company, profile: Profile) -> list[Job]:
    seen: dict[str, Job] = {}
    for term in profile.terms or [""]:
        for page in range(MAX_PAGES_PER_TERM):
            data = get_json(
                API.format(slug=company.slug),
                params={"q": term, "limit": PAGE, "offset": page * PAGE},
            )
            content = data.get("content") or []
            for p in content:
                loc = p.get("location") or {}
                pid = str(p["id"])
                raw_loc = loc.get("fullLocation") or ", ".join(
                    x for x in (loc.get("city"), loc.get("region"), loc.get("country")) if x
                )
                job = Job(
                    uid=f"smartrecruiters:{company.slug}:{pid}",
                    company=company.name,
                    title=(p.get("name") or "").strip(),
                    location=", ".join(part.strip() for part in raw_loc.split(",") if part.strip()),
                    url=f"https://jobs.smartrecruiters.com/{company.slug}/{pid}",
                    source="smartrecruiters",
                    posted_at=p.get("releasedDate"),
                    remote=bool(loc.get("remote")) or None,
                    department=(p.get("department") or {}).get("label"),
                )
                level = from_level((p.get("experienceLevel") or {}).get("id"))
                if level:
                    apply(job, level)
                seen[pid] = job
            if len(content) < PAGE:
                break
    return list(seen.values())
