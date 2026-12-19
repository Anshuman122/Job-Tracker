"""One crawl: career pages and/or job portals -> filter -> merge -> save -> alert."""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import notify, store
from .careers import ADAPTERS
from .config import DATA_DIR, load_companies, load_profile
from .detect import DetectCache
from .matcher import matches
from .models import Company, Job, Profile
from .portals import group_for

JOBS_FILE = DATA_DIR / "jobs.json"
DETECT_FILE = DATA_DIR / "detected.json"
MAX_WORKERS = 12
SCOPES = ("all", "careers", "portals", "posts")
# Workday rate-limits per IP across all its tenants, so each run crawls only a share of
# the Workday companies; the rest keep their last jobs until their turn (~every hour).
WORKDAY_PER_RUN = 40
RUN_EVERY_SECONDS = 15 * 60  # the careers workflow's cron interval


def workday_turn(ready: list[Company], now: float | None = None) -> tuple[list[Company], list[Company]]:
    """Split companies into (crawl now, wait for a later run). Non-Workday ones always crawl."""
    workday = sorted((c for c in ready if c.ats == "workday"), key=lambda c: c.name.lower())
    slots = max(1, -(-len(workday) // WORKDAY_PER_RUN))
    if slots == 1:
        return ready, []
    slot = int((time.time() if now is None else now) // RUN_EVERY_SECONDS) % slots
    later = {c.name for i, c in enumerate(workday) if i % slots != slot}
    return [c for c in ready if c.name not in later], [c for c in ready if c.name in later]


def resolve(companies: list[Company], cache: DetectCache) -> tuple[list[Company], list[Company]]:
    ready, unsupported = [], []
    for c in companies:
        if c.ats and c.slug:
            pass
        elif c.ats and not c.slug:
            found = cache.lookup(c.careers_url)
            if found and found[0] == c.ats:
                c.slug = found[1]
        else:
            found = cache.lookup(c.careers_url)
            if found:
                c.ats, c.slug = found
        if c.ats in ADAPTERS and c.slug:
            ready.append(c)
        else:
            unsupported.append(c)
    return ready, unsupported


def _filter(jobs: list[Job], profile: Profile) -> list[Job]:
    return [j for j in jobs if j.url and matches(profile, j)]


class Crawl:
    def __init__(self, profile: Profile):
        self.profile = profile
        self.fresh: dict[str, list[Job]] = {}
        self.failed: set[str] = set()
        self.stats: dict[str, dict] = {}

    def ok(self, group: str, kind: str, all_jobs: list[Job], matched: list[Job]) -> None:
        for j in matched:
            j.group = group
        self.fresh[group] = matched
        self.stats[group] = {"ats": kind, "ok": True, "fetched": len(all_jobs), "matched": len(matched)}
        print(f"  ✓ {group:<26} {kind:<16} {len(all_jobs):>5} jobs, {len(matched):>4} match")

    def fail(self, group: str, kind: str, exc: Exception) -> None:
        self.failed.add(group)
        self.stats[group] = {"ats": kind, "ok": False, "error": str(exc)[:200]}
        print(f"  ✗ {group:<26} {kind:<16} ERROR {str(exc)[:160]}")

    def careers(self, ready: list[Company]) -> None:
        def one(c: Company):
            jobs = ADAPTERS[c.ats](c, self.profile)
            return jobs, _filter(jobs, self.profile)

        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures = {pool.submit(one, c): c for c in ready}
            for fut in as_completed(futures):
                c = futures[fut]
                try:
                    all_jobs, matched = fut.result()
                except Exception as exc:  # one broken company must not stop the rest
                    self.fail(c.name, c.ats, exc)
                else:
                    self.ok(c.name, c.ats, all_jobs, matched)

    def portals(self, only_sites: list[str] | None = None) -> None:
        from .portals.jobspy_source import fetch_site

        sites = list(self.profile.portals.sites)
        if only_sites:
            skipped = [s for s in only_sites if s not in sites]
            if skipped:
                print(f"  (--sites {skipped} profile.yaml ke portals.sites me nahi hain, skip)")
            sites = [s for s in sites if s in only_sites]
        # One portal at a time, politely; LinkedIn last because it blocks the most.
        sites.sort(key=lambda s: s == "linkedin")
        for site in sites:
            group = group_for(site)
            try:
                all_jobs = fetch_site(site, self.profile)
            except Exception as exc:
                self.fail(group, "portal", exc)
            else:
                self.ok(group, "portal", all_jobs, _filter(all_jobs, self.profile))

    def posts(self) -> None:
        from .posts import group_for as post_group
        from .posts import hackernews, post_matches, telegram

        settings = self.profile.posts
        sources = [(post_group("telegram", ch), "telegram", ch) for ch in settings.telegram_channels]
        if settings.hackernews:
            sources.append((post_group("hackernews"), "hackernews", None))
        for group, kind, channel in sources:
            try:
                if kind == "telegram":
                    items = telegram.fetch_channel(channel, settings.keep_days)
                else:
                    items = hackernews.fetch(self.profile.roles)
            except Exception as exc:
                self.fail(group, kind, exc)
                continue
            matched = [job for job, text in items if job.url and post_matches(self.profile, job, text)]
            self.ok(group, kind, [job for job, _ in items], matched)


def post_groups(profile: Profile) -> dict[str, int]:
    from .posts import group_for as post_group

    days = profile.posts.keep_days
    groups = {post_group("telegram", ch): days for ch in profile.posts.telegram_channels}
    if profile.posts.hackernews:
        groups[post_group("hackernews")] = days
    return groups


def crawl(
    send_alerts: bool = True, dry_run: bool = False, scope: str = "all", sites: list[str] | None = None
) -> int:
    if scope not in SCOPES:
        raise ValueError(f"scope must be one of {SCOPES}")
    started = time.monotonic()
    profile = load_profile()
    companies = load_companies()
    portal_groups = {group_for(s) for s in profile.portals.sites}
    incremental = {g: profile.portals.keep_days for g in portal_groups} | post_groups(profile)
    active_groups = {c.name for c in companies} | set(incremental)

    run = Crawl(profile)
    unsupported: list[Company] = []
    cache = DetectCache(DETECT_FILE)

    if scope in ("all", "careers"):
        ready, unsupported = resolve(companies, cache)
        ready, later = workday_turn(ready)
        if later:
            print(f"  (Workday: is run me {sum(c.ats == 'workday' for c in ready)} companies, "
                  f"baaki {len(later)} agle runs me, purane jobs tab tak rahenge)")
        run.careers(ready)
        for c in unsupported:
            run.stats[c.name] = {"ats": None, "ok": False, "error": "hiring system pehchana nahi gaya (custom site)"}
            print(f"  ? {c.name:<26} {'unknown':<16} custom site, abhi support nahi: {c.careers_url}")

    if scope in ("all", "portals"):
        if profile.portals.sites:
            run.portals(sites)
        else:
            print("  (profile.yaml me portals.sites khaali hai, portals skip)")

    if scope in ("all", "posts"):
        if profile.posts.telegram_channels or profile.posts.hackernews:
            run.posts()
        else:
            print("  (profile.yaml me posts: khaali hai, hiring posts skip)")

    previous, old_stats = store.load(JOBS_FILE)
    result = store.merge(previous, run.fresh, run.failed, active_groups, incremental_groups=incremental)

    print(
        f"\n{len(result.jobs)} matching jobs | {len(result.new)} new | {len(result.closed)} gone | "
        f"{len(run.failed)} failed | {len(unsupported)} unsupported | {time.monotonic() - started:.0f}s"
    )
    if dry_run:
        for j in result.new[:30]:
            print(f"  NEW  [{j.source}] {j.company}: {j.title} [{j.location}] {j.url}")
        return 0

    stats = {k: v for k, v in old_stats.items() if k in active_groups}
    stats.update(run.stats)
    # Job counts move every run; only a change in health (ok/failing) is worth a commit.
    health = lambda s: {k: bool(v.get("ok")) for k, v in s.items()}  # noqa: E731
    if result.changed or health(stats) != health(old_stats):
        store.save(JOBS_FILE, result, dict(sorted(stats.items())))
        print(f"Saved {JOBS_FILE.relative_to(DATA_DIR.parent)}")
    else:
        print("Koi badlaav nahi, jobs.json same hai.")
    cache.save()

    if send_alerts and result.new:
        notify.send(result.new)
    elif result.first_run:
        print("Pehla run: alerts skip kiye (warna saare purane jobs ek saath aa jaate).")

    attempted = len(run.fresh) + len(run.failed)
    return 1 if attempted and len(run.failed) == attempted else 0
