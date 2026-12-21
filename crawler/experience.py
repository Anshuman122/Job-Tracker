"""How many years of experience a job asks for, from its title, fields or description.

Sources, best first:
1. an explicit range from the site (Naukri "3-6 Yrs", SmartRecruiters experience level)
2. the description / post text ("2+ years of experience", "Experience: 0-1 years", "Batch 2025")
3. the title's level ("SDE 2", "Engineer III", "Junior", "New Grad")

The requirement is the job's MINIMUM years. A job fits when that minimum is at most
`years + allow_over` from profile.yaml. Unknown experience is shown unless
`hide_unknown` is set.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import date

from .models import Job, Profile

_Y = r"(?:years?|yrs?)"
_NUM = r"(\d{1,2}(?:\.\d)?)"
MAX_SANE = 25  # "30 years of history" is about the company, not the job


@dataclass(frozen=True)
class Exp:
    min: float
    max: float | None
    source: str  # "range" | "text" | "title" | "level"

    def label(self) -> str:
        lo = f"{self.min:g}"
        return f"{lo}-{self.max:g} yrs" if self.max is not None else f"{lo}+ yrs"


# ---------- explicit ranges ----------

_RANGE = re.compile(rf"{_NUM}\s*(?:-|–|—|to)\s*{_NUM}\s*{_Y}", re.I)


def from_range_text(value: str | None) -> Exp | None:
    """'3-6 Yrs', '0 to 2 years' -> Exp."""
    if not value:
        return None
    m = _RANGE.search(str(value))
    if not m:
        m2 = re.search(rf"{_NUM}\s*\+?\s*{_Y}", str(value), re.I)
        return Exp(float(m2.group(1)), None, "range") if m2 else None
    lo, hi = float(m.group(1)), float(m.group(2))
    return Exp(min(lo, hi), max(lo, hi), "range")


_NAUKRI_URL = re.compile(r"-(\d{1,2})-to-(\d{1,2})-years?-", re.I)


def from_naukri_url(url: str | None) -> Exp | None:
    """Naukri job urls carry the range: .../job-listings-backend-developer-acme-pune-2-to-5-years-1234"""
    m = _NAUKRI_URL.search(url or "")
    if not m:
        return None
    lo, hi = sorted((float(m.group(1)), float(m.group(2))))
    return Exp(lo, hi, "range")


_SR_LEVELS = {
    "internship": (0, 1), "entry_level": (0, 1), "associate": (0, 2),
    "mid_senior_level": (3, None), "director": (8, None), "executive": (10, None),
}


def from_level(level_id: str | None) -> Exp | None:
    """SmartRecruiters experienceLevel id -> Exp."""
    if not level_id or level_id not in _SR_LEVELS:
        return None
    lo, hi = _SR_LEVELS[level_id]
    return Exp(lo, hi, "level")


# ---------- free text ----------

_CTX = r"(?:experience|exp\b|expertise|industry|professional|relevant|hands[- ]on|work(?:ing)?)"
_TEXT_PATTERNS = [
    # "Experience: 0-1 years", "Exp - 2 to 4 yrs"
    re.compile(rf"\b(?:experience|exp)\b[^\n\d]{{0,25}}{_NUM}\s*(?:-|–|—|to)\s*{_NUM}\s*{_Y}?", re.I),
    # "2-4 years of experience"
    re.compile(rf"{_NUM}\s*(?:-|–|—|to)\s*{_NUM}\s*{_Y}[^\n.]{{0,40}}?{_CTX}", re.I),
    # "3+ years of experience", "minimum 2 years experience", "at least 5 years in"
    re.compile(rf"(?:minimum|min\.?|at\s*least|atleast)?\s*(?:of\s*)?{_NUM}\s*\+?\s*(?:or more\s*)?{_Y}[^\n.]{{0,40}}?{_CTX}", re.I),
    # "Experience: 2+ years", "experience of 3 years"
    re.compile(rf"\b(?:experience|exp)\b[^\n\d]{{0,25}}{_NUM}\s*\+?\s*{_Y}", re.I),
]
_FRESHER = re.compile(
    r"\bfreshers?\b|\bnew\s*grad(?:uate)?s?\b|\bentry[\s-]*level\b|\b0\s*(?:years?|yrs?)\b|\bno experience\b"
    r"|\brecent graduates?\b|\bcampus (?:hire|hiring|drive)\b",
    re.I,
)
_MONTHS = re.compile(rf"\b\d{{1,2}}\s*(?:-|–|to)?\s*(?:\d{{1,2}}\s*)?months?\b[^\n.]{{0,40}}?{_CTX}", re.I)
_YEARS_LIST = r"((?:20\d\d\s*(?:[,/&|]|and|or)?\s*)+)"
_BATCH = re.compile(
    rf"\b(?:batch(?:es)?|pass(?:ed)?[\s-]*outs?|graduat(?:ing|ion)\s*years?)\b\s*[:\-–]?\s*(?:of\s*)?{_YEARS_LIST}"
    rf"|{_YEARS_LIST}\s*(?:batch(?:es)?|pass[\s-]*outs?|graduates)\b",
    re.I,
)


def strip_html(value: str | None) -> str:
    if not value:
        return ""
    text = html.unescape(value)  # Greenhouse double-escapes its HTML
    text = re.sub(r"<(?:br|/p|/li|/div|/h\d)[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return html.unescape(text)


def from_text(text: str | None, today: date | None = None) -> Exp | None:
    """Smallest stated minimum in the text (lenient: '1+ years X, 3+ years Y' -> 1)."""
    if not text:
        return None
    found: list[tuple[float, float | None]] = []
    for i, pattern in enumerate(_TEXT_PATTERNS):
        for m in pattern.finditer(text):
            nums = [float(g) for g in m.groups() if g is not None]
            if not nums or max(nums) > MAX_SANE:
                continue
            if len(nums) == 2:
                found.append((min(nums), max(nums)))
            else:
                found.append((nums[0], None))
    if _MONTHS.search(text):
        found.append((0, 1))
    if found:
        lo, hi = min(found, key=lambda x: x[0])
        return Exp(lo, hi, "text")

    batch = _BATCH.search(text)
    if batch:
        years = [int(y) for y in re.findall(r"20\d\d", batch.group(1) or batch.group(2))]
        this_year = (today or date.today()).year
        if years:
            # graduated this year or later = fresher; earlier batches add a year each
            exp = max(0, this_year - max(years))
            return Exp(exp, exp + 1, "text")
    if _FRESHER.search(text):
        return Exp(0, 1, "text")
    return None


# ---------- title ----------

_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5}
_TITLE_LEVEL = re.compile(
    r"\b(?:sde|swe|engineer|developer|programmer|analyst)\s*[-–]?\s*(?:level\s*)?(i{1,3}|iv|v|[1-5])\b", re.I
)
_JUNIOR = re.compile(
    r"\b(?:junior|jr\.?|associate|graduate|new\s*grad|entry[\s-]*level|trainee|fresher|apprentice|early\s*career)\b",
    re.I,
)
_SENIOR = re.compile(
    r"\b(?:senior|sr\.?|staff|principal|lead|architect|head|director|manager|a?vp|vice president)\b", re.I
)


def from_title(title: str | None) -> Exp | None:
    if not title:
        return None
    stated = _RANGE.search(title) or re.search(rf"{_NUM}\s*\+\s*{_Y}", title, re.I)
    if stated:  # "Backend Developer || 5-10 Years", "SDE (3+ yrs)"
        e = from_range_text(stated.group(0))
        if e and e.min <= MAX_SANE:
            return Exp(e.min, e.max, "title")
    if _SENIOR.search(title):
        return Exp(5, None, "title")
    m = _TITLE_LEVEL.search(title)
    if m:
        raw = m.group(1).lower()
        level = _ROMAN.get(raw) or int(raw)
        return Exp(0, 1, "title") if level <= 1 else Exp(2 * (level - 1), None, "title")
    if _JUNIOR.search(title):
        return Exp(0, 2, "title")
    return None


# ---------- putting it together ----------


def best(*candidates: Exp | None) -> Exp | None:
    """First known value wins; callers pass them best-first."""
    return next((c for c in candidates if c is not None), None)


def apply(job: Job, exp: Exp | None) -> None:
    job.exp_min = exp.min if exp else None
    job.exp_max = exp.max if exp else None
    job.exp_source = exp.source if exp else "unknown"


def fits(profile: Profile, job: Job) -> bool:
    settings = profile.experience
    if settings.years is None:
        return True  # experience filter switched off
    if job.exp_min is None:
        return not settings.hide_unknown
    return job.exp_min <= settings.years + settings.allow_over


def classify(job: Job, text: str | None = None) -> None:
    """Fill job.exp_* from what we know now (no network).

    An adapter may already have set a site-given range/level on the job; that wins,
    except a coarse SmartRecruiters level loses to a clear level in the title.
    """
    explicit = None
    if job.exp_source in ("range", "level") and job.exp_min is not None:
        explicit = Exp(job.exp_min, job.exp_max, job.exp_source)
    elif job.source == "naukri":
        explicit = from_naukri_url(job.url)
    title = from_title(job.title)
    if explicit and explicit.source == "level" and title:
        explicit = None
    apply(job, best(explicit, from_text(text if text is not None else job.text), title))


class ExpCache:
    """data/experience.json: what a job's detail page said, so it is fetched only once.

    Only for hiring systems whose job list has no description (Greenhouse, Workday).
    {uid: [min, max, source, "YYYY-MM-DD"]}. Entries expire after `days`.
    """

    def __init__(self, path, budget: dict[str, int] | None = None, days: int = 60):
        import json
        import threading

        self.path = path
        self.days = days
        self.budget = dict(budget or {})
        self.fetched = 0
        self._lock = threading.Lock()
        self._dirty = False
        try:
            self.data: dict[str, list] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}
        cutoff = (date.today().toordinal() - days)
        fresh = {k: v for k, v in self.data.items() if _ordinal(v[3] if len(v) > 3 else None) >= cutoff}
        self._dirty = len(fresh) != len(self.data)
        self.data = fresh

    def get(self, uid: str) -> Exp | None | bool:
        """Exp, None (checked, nothing stated) or False (never checked)."""
        v = self.data.get(uid)
        if v is None:
            return False
        return Exp(v[0], v[1], v[2]) if v[0] is not None else None

    def take(self, ats: str) -> bool:
        """One detail fetch from this run's allowance for `ats`."""
        with self._lock:
            left = self.budget.get(ats, 0)
            if left <= 0:
                return False
            self.budget[ats] = left - 1
            self.fetched += 1
            return True

    def put(self, job: Job) -> None:
        with self._lock:
            self.data[job.uid] = [job.exp_min, job.exp_max, job.exp_source, date.today().isoformat()]
            self._dirty = True

    def save(self) -> None:
        import json

        if not self._dirty:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(dict(sorted(self.data.items())), separators=(",", ":"))
        self.path.write_text(text + "\n", encoding="utf-8", newline="\n")


def _ordinal(iso: str | None) -> int:
    try:
        return date.fromisoformat(iso).toordinal() if iso else 0
    except ValueError:
        return 0
