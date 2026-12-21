from datetime import date

import pytest

from crawler import experience as ex
from crawler.models import ExperienceSettings, Job, Profile
from crawler.portals.jobspy_source import row_to_job
from crawler.store import merge

TODAY = date(2026, 12, 19)


def job(title="Software Engineer", **kw):
    return Job(uid=kw.pop("uid", "x:1"), company="Acme", title=title, location="India", url="https://a/1",
               source="greenhouse", **kw)


@pytest.mark.parametrize(
    "text,lo,hi",
    [
        ("Experience: 0-1 years", 0, 1),
        ("Exp - 2 to 4 yrs", 2, 4),
        ("We need 3+ years of experience in Java.", 3, None),
        ("Minimum 2 years experience with Python", 2, None),
        ("1+ years of professional experience. 5+ years of experience preferred", 1, None),
        ("2-5 years of relevant industry experience", 2, 5),
        ("Experience - 6 months to 1 year in backend work", 0, 1),
        ("Freshers can apply!", 0, 1),
        ("Open to new grads and entry-level candidates", 0, 1),
        ("Batch: 2025 / 2026", 0, 1),
        ("2026 batch passouts eligible", 0, 1),
        ("Batch 2023", 3, 4),
    ],
)
def test_from_text(text, lo, hi):
    e = ex.from_text(text, today=TODAY)
    assert e is not None and (e.min, e.max) == (lo, hi)


@pytest.mark.parametrize(
    "text",
    ["We build payments for India.", "Batch processing pipelines", "B.Tech degree, 4-year course", ""],
)
def test_from_text_nothing(text):
    assert ex.from_text(text, today=TODAY) is None


@pytest.mark.parametrize(
    "title,lo",
    [
        ("Software Engineer I", 0), ("SDE-1", 0), ("SDE 2", 2), ("Software Engineer II", 2),
        ("Software Engineer III", 4), ("Backend Developer IV", 6), ("Junior Backend Developer", 0),
        ("Associate Software Engineer", 0), ("Senior Software Engineer", 5), ("Software Engineer - AVP", 5),
    ],
)
def test_from_title(title, lo):
    assert ex.from_title(title).min == lo


@pytest.mark.parametrize("title", ["Software Engineer", "Software Engineer, Infrastructure", "SDET", "Engineer in Test"])
def test_from_title_unknown(title):
    assert ex.from_title(title) is None


def test_title_with_years():
    assert ex.from_title("Forward Deployed Software Engineer || 5-10 Years | Pune") == ex.Exp(5, 10, "title")
    assert ex.from_title("Backend Developer (3+ yrs)") == ex.Exp(3, None, "title")


def test_old_naukri_job_reads_url():
    j = job(exp_source="unknown")
    j.source = "naukri"
    j.url = "https://www.naukri.com/job-listings-software-engineer-acme-pune-3-to-6-years-191225"
    ex.classify(j)
    assert (j.exp_min, j.exp_max, j.exp_source) == (3, 6, "range")


def test_range_and_strip_html():
    assert ex.from_range_text("3-6 Yrs") == ex.Exp(3, 6, "range")
    assert ex.from_range_text(None) is None
    # Greenhouse sends escaped HTML
    assert "2+ years" in ex.strip_html("&lt;p&gt;You have 2+ years&lt;/p&gt;")


def test_classify_priority():
    j = job("Software Engineer II")
    j.text = "0-1 years of experience"
    ex.classify(j)
    assert (j.exp_min, j.exp_source) == (0, "text")  # description beats title

    j = job("Software Engineer")
    ex.apply(j, ex.Exp(3, None, "level"))  # SmartRecruiters "mid_senior_level"
    ex.classify(j)
    assert j.exp_min == 3
    j = job("Associate Software Engineer")
    ex.apply(j, ex.Exp(3, None, "level"))
    ex.classify(j)
    assert (j.exp_min, j.exp_source) == (0, "title")  # a clear title beats a coarse level

    j = job("Software Engineer")
    ex.classify(j)
    assert (j.exp_min, j.exp_source) == (None, "unknown")


def test_fits():
    p = Profile(experience=ExperienceSettings(years=0, allow_over=1))
    fits = lambda lo: ex.fits(p, job(exp_min=lo, exp_source="text"))  # noqa: E731
    assert fits(0) and fits(1) and not fits(2)
    assert ex.fits(p, job())  # unknown is shown
    p.experience.hide_unknown = True
    assert not ex.fits(p, job())
    assert ex.fits(Profile(), job(exp_min=8, exp_source="text"))  # filter off


def test_naukri_row_reads_range():
    row = {"id": "n1", "title": "Software Engineer", "job_url": "https://www.naukri.com/job-listings-x-2-to-5-years-1",
           "experience_range": float("nan")}
    j = row_to_job(row, "naukri")
    assert (j.exp_min, j.exp_max, j.exp_source) == (2, 5, "range")
    row["experience_range"] = "0-2 Yrs"
    assert row_to_job(row, "naukri").exp_min == 0


def test_text_never_saved():
    j = job(text="long description")
    assert "text" not in j.to_dict()
    assert Job.from_dict({**j.to_dict(), "text": "x"}).text is None


def test_merge_drops_old_jobs_that_ask_too_much():
    old = [job("SDE 2", uid="portal:1", group="portal:naukri", first_seen="2026-12-18T00:00:00+00:00",
               exp_min=2, exp_source="title")]
    p = Profile(experience=ExperienceSettings(years=0, allow_over=1))
    r = merge(old, {}, set(), {"portal:naukri"}, incremental_groups={"portal:naukri"},
              wanted=lambda j: ex.fits(p, j))
    assert r.jobs == [] and len(r.closed) == 1


def test_cache_roundtrip(tmp_path):
    path = tmp_path / "experience.json"
    c = ex.ExpCache(path, budget={"greenhouse": 1})
    assert c.get("g:1") is False
    assert c.take("greenhouse") and not c.take("greenhouse") and not c.take("workday")
    j = job(uid="g:1")
    ex.apply(j, ex.Exp(2, None, "text"))
    c.put(j)
    k = job(uid="g:2")
    ex.apply(k, None)
    c.put(k)
    c.save()
    again = ex.ExpCache(path)
    assert again.get("g:1") == ex.Exp(2, None, "text")
    assert again.get("g:2") is None
