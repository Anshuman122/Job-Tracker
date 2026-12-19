from datetime import datetime, timezone

from crawler.matcher import age_ok, location_matches, matches, title_matches
from crawler.models import Job, Profile

P = Profile(
    roles=["Software Engineer", "Backend Developer", "SDE"],
    exclude=["Senior", "Sr", "Lead", "Intern"],
    locations=["India", "Bengaluru", "Bangalore"],
    remote_ok=True,
    max_age_days=30,
)


def job(title="Software Engineer", location="Bengaluru, India", posted=None, remote=None):
    return Job(uid="x", company="Acme", title=title, location=location, url="https://x", source="t",
               posted_at=posted, remote=remote)


def test_title_roles_and_excludes():
    assert title_matches(P, "Software Engineer II")
    assert title_matches(P, "SDE-2, Payments")
    assert title_matches(P, "Backend  Developer (Node.js)")
    assert title_matches(P, "software-engineer")
    assert not title_matches(P, "Senior Software Engineer")
    assert not title_matches(P, "Sr. Software Engineer")
    assert not title_matches(P, "Software Engineer Intern")
    assert not title_matches(P, "Product Designer")
    # whole words only: "SDE" must not match inside "Insider"
    assert not title_matches(P, "Insider Risk Analyst")


def test_location():
    assert location_matches(P, job(location="Bangalore, Karnataka"))
    assert location_matches(P, job(location="Remote"))
    assert location_matches(P, job(location="Remote - India"))
    assert location_matches(P, job(location=""))  # unknown -> keep
    assert not location_matches(P, job(location="Remote - US"))
    assert not location_matches(P, job(location="London, UK"))
    no_remote = Profile(roles=P.roles, locations=P.locations, remote_ok=False)
    assert not location_matches(no_remote, job(location="Remote"))


def test_age():
    now = datetime(2026, 12, 19, tzinfo=timezone.utc)
    assert age_ok(P, job(posted="2026-12-01T10:00:00Z"), now)
    assert not age_ok(P, job(posted="2026-10-01T10:00:00+05:30"), now)
    assert age_ok(P, job(posted=None), now)
    assert age_ok(Profile(), job(posted="2020-01-01"), now)


def test_matches_all_together():
    now = datetime(2026, 12, 19, tzinfo=timezone.utc)
    assert matches(P, job(posted="2026-12-10"), now)
    assert not matches(P, job(title="Senior Software Engineer"), now)
