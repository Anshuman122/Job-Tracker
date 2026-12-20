"""Adapters for hiring systems behind official career pages."""
from __future__ import annotations

from typing import Callable

from ..models import Company, Job, Profile
from . import ashby, greenhouse, lever, smartrecruiters, workday

Fetcher = Callable[[Company, Profile], list[Job]]

ADAPTERS: dict[str, Fetcher] = {
    "greenhouse": greenhouse.fetch,
    "lever": lever.fetch,
    "ashby": ashby.fetch,
    "smartrecruiters": smartrecruiters.fetch,
    "workday": workday.fetch,
}

# Systems whose job list carries no description: the full text is fetched per job,
# only for jobs that already match, to read how much experience they ask for.
DETAILS: dict[str, Callable[[Company, Job], str]] = {
    "greenhouse": greenhouse.description,
    "workday": workday.description,
}
