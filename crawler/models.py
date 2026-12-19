from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Company:
    name: str
    careers_url: str
    ats: str | None = None
    slug: str | None = None

    @property
    def key(self) -> str:
        return f"{self.ats}:{self.slug}"


@dataclass
class PortalSettings:
    sites: list[str] = field(default_factory=list)
    locations: list[str] = field(default_factory=lambda: ["India"])
    country: str = "India"          # Indeed / Glassdoor country
    hours_old: int = 24             # only jobs posted in the last N hours
    results_per_search: int = 30
    keep_days: int = 14             # portal jobs stay on the dashboard this long
    search_terms: list[str] = field(default_factory=list)


@dataclass
class PostSettings:
    telegram_channels: list[str] = field(default_factory=list)
    hackernews: bool = False
    keep_days: int = 7      # posts stay on the dashboard this long


@dataclass
class Profile:
    roles: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    locations: list[str] = field(default_factory=list)
    remote_ok: bool = True
    max_age_days: int = 0
    search_terms: list[str] = field(default_factory=list)
    portals: PortalSettings = field(default_factory=PortalSettings)
    posts: PostSettings = field(default_factory=PostSettings)

    @property
    def terms(self) -> list[str]:
        """Words to type into search boxes of large boards (Workday, SmartRecruiters)."""
        return self.search_terms or self.roles

    @property
    def portal_terms(self) -> list[str]:
        return self.portals.search_terms or self.terms


@dataclass
class Job:
    uid: str            # stable id: "<ats>:<slug>:<job id>"
    company: str
    title: str
    location: str
    url: str            # official job page (where you apply)
    source: str         # e.g. "greenhouse"
    posted_at: str | None = None   # ISO date/time if the site gives one
    remote: bool | None = None
    department: str | None = None
    first_seen: str | None = None  # set by the store
    group: str | None = None       # what was crawled to find it: company name, "portal:<site>", "posts:..."
    post_url: str | None = None    # for hiring posts: the post itself (url = the apply link in it)

    @property
    def group_key(self) -> str:
        return self.group or self.company

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Job":
        known = {k: d.get(k) for k in cls.__dataclass_fields__}
        return cls(**known)
