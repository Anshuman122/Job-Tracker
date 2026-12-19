from datetime import datetime, timedelta, timezone

from crawler.dedupe import dedupe, norm_company
from crawler.models import Job
from crawler.portals.jobspy_source import row_to_job
from crawler.store import merge

NOW = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)
LI = "portal:linkedin"
NK = "portal:naukri"


def job(uid, company="PayPal", title="Software Engineer", source="linkedin", group=LI, first_seen=None):
    return Job(uid=uid, company=company, title=title, location="Bengaluru, India", url=f"https://x/{uid}",
               source=source, group=group, first_seen=first_seen)


def test_row_to_job_prefers_company_apply_link_and_handles_nan():
    row = {
        "id": "in-123", "title": "Software Engineer", "company": "PayPal", "location": "KA, India",
        "job_url": "https://in.indeed.com/viewjob?jk=123",
        "job_url_direct": "https://paypal.eightfold.ai/careers/job/1",
        "date_posted": datetime(2026, 12, 18).date(), "is_remote": False,
    }
    j = row_to_job(row, "indeed")
    assert j.uid == "indeed:in-123" and j.group == "portal:indeed"
    assert j.url == "https://paypal.eightfold.ai/careers/job/1"
    assert j.posted_at == "2026-12-18" and j.remote is False

    row.update(job_url_direct=float("nan"), company=float("nan"), is_remote=float("nan"))
    j = row_to_job(row, "indeed")
    assert j.url == "https://in.indeed.com/viewjob?jk=123"
    assert j.company == "Unknown" and j.remote is None

    assert row_to_job({"id": "x", "title": "T", "job_url": None}, "indeed") is None


def test_portal_jobs_stay_until_keep_days():
    old = (NOW - timedelta(days=3)).isoformat()
    ancient = (NOW - timedelta(days=20)).isoformat()
    prev = [job("li:1", first_seen=old), job("li:2", title="Backend Developer", first_seen=ancient)]
    r = merge(prev, {LI: [job("li:3", title="SDE 2")]}, set(), {LI}, incremental_groups={LI}, keep_days=14, now=NOW)
    ids = {j.uid for j in r.jobs}
    assert ids == {"li:1", "li:3"}   # li:1 kept (3 days), li:2 expired (20 days)
    assert [j.uid for j in r.new] == ["li:3"]


def test_groups_not_crawled_this_run_are_untouched():
    prev = [
        job("li:1", first_seen=NOW.isoformat()),
        Job(uid="gh:1", company="Groww", title="SDE", location="India", url="https://g", source="greenhouse",
            group="Groww", first_seen=NOW.isoformat()),
    ]
    # a careers-only run: portal group active but not crawled
    r = merge(prev, {"Groww": [prev[1]]}, set(), {"Groww", LI}, incremental_groups={LI}, now=NOW)
    assert {j.uid for j in r.jobs} == {"li:1", "gh:1"} and not r.changed


def test_dedupe_prefers_career_page_then_portal_rank():
    career = Job(uid="gh:9", company="PayPal Inc.", title="Software Engineer", location="Bengaluru",
                 url="https://paypal/careers/9", source="greenhouse", group="PayPal")
    li = job("li:9")
    nk = job("nk:9", source="naukri", group=NK)
    other_title = job("li:10", title="Data Engineer")
    same_site_twin = job("li:11")  # same title on the same portal (often another city): kept
    out = {j.uid for j in dedupe([li, nk, career, other_title, same_site_twin])}
    assert out == {"gh:9", "li:10"}

    out = {j.uid for j in dedupe([nk, li, same_site_twin])}
    assert out == {"li:9", "li:11"}  # linkedin outranks naukri


def test_norm_company():
    assert norm_company("Nexidat Technologies Private Limited") == "nexidat technologies"
    assert norm_company("ZEISS Group") == "zeiss"
    assert norm_company("Harman International") == norm_company("Harman")
    assert norm_company("PayPal, Inc.") == norm_company("PayPal")
    assert norm_company("The Group") == "the group"  # never strip to nothing
