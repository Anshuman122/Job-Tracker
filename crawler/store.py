"""Keeps data/jobs.json: the matching open jobs, with when we first saw each one.

Jobs belong to a *group*: what was crawled to find them.
- a company (career page): each crawl returns its FULL job list, so a job that
  disappears is closed.
- a portal ("portal:linkedin"...): each search returns only RECENT jobs, so jobs
  that are not returned again stay for `keep_days` after we first saw them.
Groups not crawled in this run (e.g. portals during a career-page run) are left as they are.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from .dedupe import dedupe
from .matcher import parse_date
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


def load(path: Path) -> tuple[list[Job] | None, dict]:
    """Returns (jobs, per-group stats). jobs is None when the file doesn't exist yet."""
    if not path.exists():
        return None, {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [Job.from_dict(d) for d in raw.get("jobs", [])], raw.get("companies") or {}


def _sort_key(job: Job):
    return (job.first_seen or "", job.posted_at or "")


def merge(
    previous: list[Job] | None,
    fresh_by_group: dict[str, list[Job]],
    failed_groups: set[str],
    active_groups: set[str],
    incremental_groups: set[str] | frozenset | dict[str, int] = frozenset(),
    keep_days: int = 14,
    now: datetime | None = None,
    wanted: Callable[[Job], bool] | None = None,
) -> MergeResult:
    """incremental_groups: groups whose crawl returns only recent jobs. A dict maps each
    group to its own keep_days; a set uses `keep_days` for all of them.
    wanted: old jobs that fail it are dropped (e.g. the profile's filters got stricter)."""
    now = now or datetime.now(timezone.utc)
    stamp = now.isoformat(timespec="seconds")
    first_run = previous is None
    prev = {j.uid: j for j in previous or []}

    out: dict[str, Job] = {}
    new: list[Job] = []
    updated = 0
    for group, jobs in fresh_by_group.items():
        for job in jobs:
            if job.uid in out:
                continue
            job.group = job.group or group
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
        if job.uid in out:
            continue
        if wanted is not None and not wanted(job):
            continue
        group = job.group_key
        if group not in active_groups:
            continue  # removed from config
        if group in incremental_groups:
            days = incremental_groups[group] if isinstance(incremental_groups, dict) else keep_days
            seen = parse_date(job.first_seen)
            if seen is not None and seen < now - timedelta(days=days):
                continue  # portal job / post older than keep_days
            out[job.uid] = job
        elif group in fresh_by_group and group not in failed_groups:
            continue  # career page crawled fine and the job is gone: closed
        else:
            out[job.uid] = job  # failed or not crawled this run: keep

    final = dedupe(sorted(out.values(), key=_sort_key, reverse=True))
    final_ids = {j.uid for j in final}
    closed = [j for uid, j in prev.items() if uid not in final_ids]
    new = [j for j in new if j.uid in final_ids]
    return MergeResult(jobs=final, new=[] if first_run else new, closed=closed, first_run=first_run, updated=updated)


def save(path: Path, result: MergeResult, stats: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(result.jobs),
        "companies": stats,
        "jobs": [j.to_dict() for j in result.jobs],
    }
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
