from datetime import datetime, timezone

from crawler.dedupe import dedupe
from crawler.models import Job, Profile
from crawler.posts import extract_fields, post_matches
from crawler.posts.hackernews import comment_to_job, parse_header
from crawler.posts.telegram import message_to_job, parse_page

P = Profile(
    roles=["Software Engineer", "Backend Developer", "SDE"],
    exclude=["Senior", "Intern"],
    locations=["India", "Bengaluru", "Bangalore", "Pune"],
    remote_ok=True,
)

TG_HTML = """
<div class="tgme_widget_message_wrap"><div class="tgme_widget_message js-widget_message" data-post="TechUprise_Updates/11370">
 <div class="tgme_widget_message_text js-message_text" dir="auto">📌Siemens<br/>Position: Jr Software Engineer<br/>
 Experience: 0-1 (Years)<br/>Location: Bangalore, India<br/>Apply Now: <a href="https://jobs.siemens.com/en_US/job/1?a=1&amp;b=2">https://jobs.siemens.com/en_US/job/1</a></div>
 <a class="tgme_widget_message_date" href="https://t.me/TechUprise_Updates/11370"><time datetime="2026-12-19T05:52:11+00:00" class="time">05:52</time></a>
</div></div>
<div class="tgme_widget_message_wrap"><div class="tgme_widget_message" data-post="TechUprise_Updates/11371">
 <div class="tgme_widget_message_photo_wrap"></div>
</div></div>
"""


def tj(text, location=""):
    return Job(uid="t", company="X", title=extract_fields(text).get("title") or text[:50], location=location,
               url="https://x", source="telegram")


def test_extract_fields_patterns():
    f = extract_fields("Pluang is hiring for SDE 1 role\n\nExperience Required: 0-1 years\nApply: https://a")
    assert f["company"] == "Pluang" and f["title"] == "SDE 1"
    f = extract_fields("Software Engineer - Backend Hiring At Micro1 AI\nBatch: 2025 | Location: Remote")
    assert f["company"] == "Micro1 AI" and f["title"] == "Software Engineer - Backend"
    f = extract_fields("🔹 Company Name: Acme Corp\n🔹 Role: Backend Developer\n🔹 Location: Pune")
    assert f == {"company": "Acme Corp", "title": "Backend Developer", "location": "Pune",
                 "headline": "Company Name: Acme Corp"}


def test_telegram_page_to_job():
    msgs = parse_page(TG_HTML)
    assert [m["id"] for m in msgs] == [11370]  # photo-only message skipped
    job = message_to_job(msgs[0], "posts:telegram:TechUprise_Updates")
    assert job.uid == "telegram:techuprise_updates/11370"
    assert job.company == "Siemens" and job.title == "Jr Software Engineer"
    assert job.location == "Bangalore, India"
    assert job.url == "https://jobs.siemens.com/en_US/job/1?a=1&b=2"
    assert job.post_url == "https://t.me/TechUprise_Updates/11370"
    assert job.posted_at == "2026-12-19T05:52:11+00:00"


def test_hn_header_and_closed_posts():
    f = parse_header("Scripbox | Software Engineer (Backend) | Bangalore, India | ONSITE", "", P.roles)
    assert f == {"company": "Scripbox", "title": "Software Engineer (Backend)", "location": "Bangalore, India | ONSITE"}
    assert parse_header("Hi James, great post", "", P.roles) is None
    closed = {"id": 1, "text": "CLOSED: we are no longer accepting applications | Software Engineer | Remote"}
    assert comment_to_job(closed, P.roles) is None
    ok = {"id": 2, "created_at": "2026-12-01T16:02:00Z",
          "text": "Acme | Backend Developer | REMOTE (Global)<p>Apply: <a href=\"https://acme.dev/jobs\">x</a>"}
    job, text = comment_to_job(ok, P.roles)
    assert job.url == "https://acme.dev/jobs" and job.post_url.endswith("id=2") and job.location == "REMOTE (Global)"


def test_post_location_rules():
    now_ok = Profile(**{**P.__dict__, "max_age_days": 0})
    assert post_matches(now_ok, tj("Acme is hiring for SDE 2\nLocation: Bengaluru"), "")
    assert post_matches(now_ok, tj("Acme is hiring Backend Developer"), "Acme is hiring Backend Developer, remote")
    assert not post_matches(now_ok, tj("Acme is hiring Backend Developer"), "Backend Developer, US remote")
    assert not post_matches(now_ok, tj("Acme is hiring Backend Developer"), "Backend Developer. Remote (US only)")
    assert post_matches(now_ok, tj("Acme: SDE"), "SDE role, Remote (US or India)")  # India mentioned wins
    assert not post_matches(now_ok, tj("Acme is hiring Senior SDE"), "Senior SDE")  # exclude on title
    assert not post_matches(now_ok, tj("Acme is hiring a designer"), "Product designer")  # no role


def test_reposts_collapse():
    def post(uid, company, title, url, seen):
        return Job(uid=uid, company=company, title=title, location="", url=url, source="telegram",
                   post_url=f"https://t.me/{uid}", first_seen=seen)

    a = post("c1/1", "Siemens", "Software Engineer", "https://siemens/1", "2026-12-18")
    b = post("c2/9", "Siemens", "Software Engineer", "https://siemens/1?ref=x", "2026-12-19")  # same company+title
    c = post("c3/5", "@c3", "New opening!", "https://siemens/1", "2026-12-19")                # same apply link
    d = post("c3/6", "@c3", "New opening!", "https://other/2", "2026-12-19")                  # unknown company: kept
    career = Job(uid="gh:1", company="Siemens", title="Software Engineer II", location="", url="https://siemens/1",
                 source="greenhouse")
    out = {j.uid for j in dedupe([career, a, b, c, d])}
    assert out == {"gh:1", "c3/6"}  # a: same link as the career job; b: same company+title as a; c: same link
