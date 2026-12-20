"""CLI.

    python -m crawler run              # crawl everything + save + Telegram alerts
    python -m crawler run --only careers   # only official career pages
    python -m crawler run --only portals   # only LinkedIn / Indeed / Naukri / Glassdoor
    python -m crawler run --only portals --sites linkedin,glassdoor   # just these portals
    python -m crawler run --only posts     # Telegram job channels + Hacker News hiring thread
    python -m crawler run --only careers --skip-ats workday   # GitHub: Workday blocks its IPs
    python -m crawler run --only careers --ats workday        # PC task: only Workday companies
    python -m crawler run --dry-run    # crawl and print, change nothing
    python -m crawler detect <url>...  # which hiring system a careers URL uses
    python -m crawler telegram-test    # send a test message
"""
from __future__ import annotations

import argparse
import sys

from .detect import detect


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="crawler")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="crawl all companies")
    p_run.add_argument("--no-notify", action="store_true", help="don't send Telegram alerts")
    p_run.add_argument("--dry-run", action="store_true", help="print results, don't write files or alert")
    p_run.add_argument(
        "--only", choices=["all", "careers", "portals", "posts"], default="all",
        help="careers = official career pages, portals = LinkedIn/Indeed/Naukri/Glassdoor, "
        "posts = Telegram channels + Hacker News",
    )
    p_run.add_argument(
        "--sites", default="",
        help="comma list: crawl only these portals this run, e.g. linkedin,glassdoor (must be in profile.yaml)",
    )
    p_run.add_argument(
        "--ats", default="",
        help="comma list: crawl only career pages on these hiring systems, e.g. workday",
    )
    p_run.add_argument(
        "--skip-ats", default="",
        help="comma list: skip career pages on these hiring systems, e.g. workday (they keep their last jobs)",
    )

    p_det = sub.add_parser("detect", help="detect the hiring system of careers URLs")
    p_det.add_argument("urls", nargs="+")

    sub.add_parser("telegram-test", help="send a test Telegram message")

    args = parser.parse_args(argv)

    if args.cmd == "run":
        from .run import crawl

        def as_list(text: str) -> list[str] | None:
            return [s.strip().lower() for s in text.split(",") if s.strip()] or None

        return crawl(
            send_alerts=not args.no_notify, dry_run=args.dry_run, scope=args.only, sites=as_list(args.sites),
            ats=as_list(args.ats), skip_ats=as_list(args.skip_ats),
        )

    if args.cmd == "detect":
        for url in args.urls:
            found = detect(url)
            if found:
                print(f"{url}\n  ats: {found[0]}\n  slug: {found[1]}")
            else:
                print(f"{url}\n  pehchana nahi gaya (custom site). companies.yaml me `ats` aur `slug` khud likho.")
        return 0

    if args.cmd == "telegram-test":
        from .models import Job
        from .notify import send

        job = Job(
            uid="test", company="Job Tracker", title="Test alert: setup sahi hai", location="",
            url="https://github.com/Anshuman122/Job-Tracker", source="test",
        )
        return 0 if send([job]) else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
