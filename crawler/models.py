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
class Profile:
    roles: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    locations: list[str] = field(default_factory=list)
    remote_ok: bool = True
    max_age_days: int = 0
    search_terms: list[str] = field(default_factory=list)

    @property
    def terms(self) -> list[str]:
        """Words to type into search boxes of large boards (Workday, SmartRecruiters)."""
        return self.search_terms or self.roles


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

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Job":
        known = {k: d.get(k) for k in cls.__dataclass_fields__}
        return cls(**known)
