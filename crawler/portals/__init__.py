"""Job portals (LinkedIn, Indeed, Naukri, Glassdoor, Google Jobs) via JobSpy.

Portal searches return only recent jobs (last `hours_old` hours), not a full list,
so the store keeps portal jobs for `keep_days` instead of marking them closed.
"""
from __future__ import annotations

PORTAL_SOURCES = ("linkedin", "naukri", "indeed", "glassdoor", "google")


def group_for(site: str) -> str:
    return f"portal:{site}"


def is_portal_group(group: str) -> bool:
    return group.startswith("portal:")
