"""Ashby public job board API: api.ashbyhq.com/posting-api/job-board/<slug>"""
from __future__ import annotations

from ..experience import strip_html
from ..http import get_json
from ..models import Company, Job, Profile

API = "https://api.ashbyhq.com/posting-api/job-board/{slug}"


def fetch(company: Company, profile: Profile) -> list[Job]:
    data = get_json(API.format(slug=company.slug))
    jobs = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        locations = [j.get("location") or ""]
        for extra in j.get("secondaryLocations") or []:
            name = extra.get("location") if isinstance(extra, dict) else extra
            if name:
                locations.append(name)
        workplace = (j.get("workplaceType") or "").lower()
        jobs.append(
            Job(
                uid=f"ashby:{company.slug}:{j['id']}",
                company=company.name,
                title=(j.get("title") or "").strip(),
                location=" | ".join(x for x in locations if x),
                url=j.get("jobUrl") or j.get("applyUrl") or "",
                source="ashby",
                posted_at=j.get("publishedAt"),
                remote=(workplace == "remote") or bool(j.get("isRemote") and workplace != "onsite") or None,
                department=j.get("department"),
                text=j.get("descriptionPlain") or strip_html(j.get("descriptionHtml")),
            )
        )
    return jobs
