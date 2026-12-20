from __future__ import annotations

from pathlib import Path

import yaml

from .models import Company, ExperienceSettings, PortalSettings, PostSettings, Profile

SUPPORTED_PORTALS = ("linkedin", "indeed", "naukri", "glassdoor", "google")


def _load_portals(raw: dict | None) -> PortalSettings:
    raw = raw or {}
    defaults = PortalSettings()
    sites = [str(s).strip().lower() for s in raw.get("sites") or []]
    unknown = [s for s in sites if s not in SUPPORTED_PORTALS]
    if unknown:
        raise ValueError(f"profile.yaml portals.sites: unknown {unknown}; supported: {list(SUPPORTED_PORTALS)}")
    return PortalSettings(
        sites=sites,
        locations=[str(x) for x in raw.get("locations") or defaults.locations],
        country=str(raw.get("country") or defaults.country),
        hours_old=int(raw.get("hours_old") or defaults.hours_old),
        results_per_search=int(raw.get("results_per_search") or defaults.results_per_search),
        keep_days=int(raw.get("keep_days") or defaults.keep_days),
        search_terms=[str(x) for x in raw.get("search_terms") or []],
    )

ROOT = Path(__file__).resolve().parent.parent
COMPANIES_FILE = ROOT / "companies.yaml"
PROFILE_FILE = ROOT / "profile.yaml"
DATA_DIR = ROOT / "data"


def load_profile(path: Path = PROFILE_FILE) -> Profile:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return Profile(
        roles=[str(x) for x in raw.get("roles") or []],
        exclude=[str(x) for x in raw.get("exclude") or []],
        locations=[str(x) for x in raw.get("locations") or []],
        remote_ok=bool(raw.get("remote_ok", True)),
        max_age_days=int(raw.get("max_age_days") or 0),
        search_terms=[str(x) for x in raw.get("search_terms") or []],
        portals=_load_portals(raw.get("portals")),
        posts=_load_posts(raw.get("posts")),
        experience=_load_experience(raw.get("experience")),
    )


def _load_experience(raw: dict | None) -> ExperienceSettings:
    raw = raw or {}
    years = raw.get("years")
    return ExperienceSettings(
        years=float(years) if years is not None and str(years).strip() != "" else None,
        allow_over=float(raw.get("allow_over", 1) or 0),
        hide_unknown=bool(raw.get("hide_unknown", False)),
    )


def _load_posts(raw: dict | None) -> PostSettings:
    raw = raw or {}
    channels = []
    for ch in raw.get("telegram_channels") or []:
        # accept "name", "@name", "t.me/name", "https://t.me/s/name"
        name = str(ch).strip().rstrip("/").split("/")[-1].lstrip("@")
        if name and name not in channels:
            channels.append(name)
    return PostSettings(
        telegram_channels=channels,
        hackernews=bool(raw.get("hackernews", False)),
        keep_days=int(raw.get("keep_days") or PostSettings().keep_days),
    )


def load_companies(path: Path = COMPANIES_FILE) -> list[Company]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out = []
    for i, c in enumerate(raw.get("companies") or []):
        if not c or not c.get("name") or not c.get("careers_url"):
            raise ValueError(f"companies.yaml entry #{i + 1} needs 'name' and 'careers_url'")
        out.append(
            Company(
                name=str(c["name"]).strip(),
                careers_url=str(c["careers_url"]).strip(),
                ats=(str(c["ats"]).strip().lower() if c.get("ats") else None),
                slug=(str(c["slug"]).strip() if c.get("slug") else None),
            )
        )
    return out
