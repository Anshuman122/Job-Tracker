"""Lever public postings API: api.lever.co/v0/postings/<slug>?mode=json (EU fallback)."""
from __future__ import annotations

from datetime import datetime, timezone

from ..http import HttpError, get_json
from ..models import Company, Job, Profile

APIS = (
    "https://api.lever.co/v0/postings/{slug}?mode=json",
    "https://api.eu.lever.co/v0/postings/{slug}?mode=json",
)


def _postings(slug: str) -> list[dict]:
    last: Exception | None = None
    for api in APIS:
        try:
            data = get_json(api.format(slug=slug))
            if isinstance(data, list):
                return data
        except HttpError as exc:
            if exc.status != 404:
                raise
            last = exc
    raise last or RuntimeError(f"No Lever board for {slug}")


def fetch(company: Company, profile: Profile) -> list[Job]:
    jobs = []
    for p in _postings(company.slug):
        cats = p.get("categories") or {}
        locations = cats.get("allLocations") or ([cats["location"]] if cats.get("location") else [])
        created = p.get("createdAt")
        posted = (
            datetime.fromtimestamp(created / 1000, tz=timezone.utc).isoformat() if isinstance(created, (int, float)) else None
        )
        workplace = (p.get("workplaceType") or "").lower()
        jobs.append(
            Job(
                uid=f"lever:{company.slug}:{p['id']}",
                company=company.name,
                title=(p.get("text") or "").strip(),
                location=" | ".join(locations),
                url=p.get("hostedUrl") or p.get("applyUrl") or "",
                source="lever",
                posted_at=posted,
                remote=(workplace == "remote") if workplace else None,
                department=cats.get("team"),
                text=_text(p),
            )
        )
    return jobs


def _text(p: dict) -> str:
    from ..experience import strip_html

    parts = [p.get("descriptionPlain") or ""]
    for item in p.get("lists") or []:
        parts.append(f"{item.get('text') or ''}\n{strip_html(item.get('content'))}")
    parts.append(p.get("additionalPlain") or "")
    return "\n".join(x for x in parts if x)
