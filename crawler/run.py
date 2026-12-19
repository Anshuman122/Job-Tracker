"""One crawl: resolve each company's ATS, fetch its jobs, filter, merge, alert."""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import notify, store
from .careers import ADAPTERS
from .config import DATA_DIR, load_companies, load_profile
from .detect import DetectCache
from .matcher import matches
from .models import Company, Job, Profile

JOBS_FILE = DATA_DIR / "jobs.json"
DETECT_FILE = DATA_DIR / "detected.json"
MAX_WORKERS = 6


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


def _crawl_one(company: Company, profile: Profile) -> tuple[list[Job], list[Job]]:
    jobs = ADAPTERS[company.ats](company, profile)
    return jobs, [j for j in jobs if j.url and matches(profile, j)]


def crawl(send_alerts: bool = True, dry_run: bool = False) -> int:
    started = time.monotonic()
    profile = load_profile()
    companies = load_companies()
    cache = DetectCache(DETECT_FILE)
    ready, unsupported = resolve(companies, cache)

    fresh: dict[str, list[Job]] = {}
    failed: set[str] = set()
    stats: dict[str, dict] = {}

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(_crawl_one, c, profile): c for c in ready}
        for fut in as_completed(futures):
            c = futures[fut]
            try:
                all_jobs, matched = fut.result()
            except Exception as exc:  # one broken company must not stop the rest
                failed.add(c.name)
                stats[c.name] = {"ats": c.ats, "ok": False, "error": str(exc)[:200]}
                print(f"  ✗ {c.name:<24} {c.ats:<16} ERROR {exc}")
                continue
            fresh[c.name] = matched
            stats[c.name] = {"ats": c.ats, "ok": True, "fetched": len(all_jobs), "matched": len(matched)}
            print(f"  ✓ {c.name:<24} {c.ats:<16} {len(all_jobs):>5} jobs, {len(matched):>4} match")

    for c in unsupported:
        stats[c.name] = {"ats": None, "ok": False, "error": "hiring system pehchana nahi gaya (custom site)"}
        print(f"  ? {c.name:<24} {'unknown':<16} custom site, abhi support nahi: {c.careers_url}")

    previous = store.load(JOBS_FILE)
    result = store.merge(previous, fresh, failed, {c.name for c in companies})

    print(
        f"\n{len(result.jobs)} matching jobs | {len(result.new)} new | {len(result.closed)} closed | "
        f"{len(failed)} failed | {len(unsupported)} unsupported | {time.monotonic() - started:.0f}s"
    )
    if dry_run:
        for j in result.new[:20]:
            print(f"  NEW  {j.company}: {j.title} [{j.location}] {j.url}")
        return 0

    if result.changed:
        store.save(JOBS_FILE, result, dict(sorted(stats.items())))
        print(f"Saved {JOBS_FILE.relative_to(DATA_DIR.parent)}")
    else:
        print("Koi badlaav nahi, jobs.json same hai.")
    cache.save()

    if send_alerts and result.new:
        notify.send(result.new)
    elif result.first_run:
        print("Pehla run: alerts skip kiye (warna saare purane jobs ek saath aa jaate).")

    return 1 if ready and len(failed) == len(ready) else 0
