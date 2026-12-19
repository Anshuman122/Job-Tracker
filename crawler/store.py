"""Keeps data/jobs.json: the matching open jobs, with when we first saw each one."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .models import Job


@dataclass
class MergeResult:
    jobs: list[Job]
    new: list[Job] = field(default_factory=list)
    closed: list[Job] = field(default_factory=list)
    first_run: bool = False
    updated: int = 0  # existing jobs whose details (title, location...) changed

    @property
    def changed(self) -> bool:
        return bool(self.new or self.closed or self.updated) or self.first_run


def load(path: Path) -> list[Job] | None:
    if not path.exists():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Job.from_dict(d) for d in raw.get("jobs", [])]


def _sort_key(job: Job):
    return (job.first_seen or "", job.posted_at or "")


def merge(
    previous: list[Job] | None,
    fresh_by_company: dict[str, list[Job]],
    failed_companies: set[str],
    active_companies: set[str],
    now: datetime | None = None,
) -> MergeResult:
    """Combine last run's jobs with this run's.

    - companies fetched OK: their job list is replaced by the fresh one
    - companies that failed this run: keep their old jobs (don't mark closed)
    - companies removed from companies.yaml: dropped
    """
    stamp = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    first_run = previous is None
    prev = {j.uid: j for j in previous or []}

    out: dict[str, Job] = {}
    new: list[Job] = []
    updated = 0
    for company, jobs in fresh_by_company.items():
        for job in jobs:
            if job.uid in out:
                continue
            old = prev.get(job.uid)
            job.first_seen = old.first_seen if old and old.first_seen else stamp
            if old and old.posted_at:
                # keep the first date we saw; Workday's "30+ days ago" would otherwise drift daily
                job.posted_at = old.posted_at
            if not old:
                new.append(job)
            elif old.to_dict() != job.to_dict():
                updated += 1
            out[job.uid] = job

    for job in prev.values():
        if job.uid not in out and job.company in failed_companies and job.company in active_companies:
            out[job.uid] = job

    closed = [j for uid, j in prev.items() if uid not in out]
    jobs = sorted(out.values(), key=_sort_key, reverse=True)
    return MergeResult(jobs=jobs, new=[] if first_run else new, closed=closed, first_run=first_run, updated=updated)


def save(path: Path, result: MergeResult, stats: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(result.jobs),
        "companies": stats,
        "jobs": [j.to_dict() for j in result.jobs],
    }
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
