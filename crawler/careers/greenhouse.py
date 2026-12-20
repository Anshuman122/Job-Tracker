"""Greenhouse public job board API: boards-api.greenhouse.io/v1/boards/<slug>/jobs"""
from __future__ import annotations

from ..http import get_json
from ..models import Company, Job, Profile

API = "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"


def fetch(company: Company, profile: Profile) -> list[Job]:
    data = get_json(API.format(slug=company.slug))
    jobs = []
    for j in data.get("jobs", []):
        location = (j.get("location") or {}).get("name") or ""
        jobs.append(
            Job(
                uid=f"greenhouse:{company.slug}:{j['id']}",
                company=company.name,
                title=(j.get("title") or "").strip(),
                location=location.strip(),
                url=j.get("absolute_url") or "",
                source="greenhouse",
                posted_at=j.get("first_published") or j.get("updated_at"),
                remote=("remote" in location.lower()) or None,
            )
        )
    return jobs


def description(company: Company, job: Job) -> str:
    """The job's full text (the list API has none). Used to read the experience it asks for."""
    from ..experience import strip_html

    job_id = job.uid.rsplit(":", 1)[-1]
    data = get_json(API.format(slug=company.slug) + f"/{job_id}")
    return strip_html(data.get("content"))
