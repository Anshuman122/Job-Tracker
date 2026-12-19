from crawler.careers.workday import parse_posted_on, split_slug
from crawler.detect import detect_in_text
from datetime import datetime, timezone


def test_detect_from_urls():
    assert detect_in_text("https://boards.greenhouse.io/groww") == ("greenhouse", "groww")
    assert detect_in_text("https://job-boards.greenhouse.io/databricks/jobs/123") == ("greenhouse", "databricks")
    assert detect_in_text('<script src="https://boards.greenhouse.io/embed/job_board/js?for=stripe">') == (
        "greenhouse", "stripe")
    assert detect_in_text("https://jobs.lever.co/cred") == ("lever", "cred")
    assert detect_in_text("https://jobs.eu.lever.co/acme/abc") == ("lever", "acme")
    assert detect_in_text("https://jobs.ashbyhq.com/sarvam") == ("ashby", "sarvam")
    assert detect_in_text("https://jobs.smartrecruiters.com/BoschGroup") == ("smartrecruiters", "BoschGroup")
    assert detect_in_text("https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite") == (
        "workday", "nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite")
    assert detect_in_text("https://careers.infosys.com") is None


def test_workday_helpers():
    assert split_slug("nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite") == (
        "nvidia.wd5.myworkdayjobs.com", "nvidia", "NVIDIAExternalCareerSite")
    today = datetime(2026, 12, 19, tzinfo=timezone.utc)
    assert parse_posted_on("Posted Today", today) == "2026-12-19"
    assert parse_posted_on("Posted Yesterday", today) == "2026-12-18"
    assert parse_posted_on("Posted 5 Days Ago", today) == "2026-12-14"
    assert parse_posted_on("Posted 30+ Days Ago", today) == "2026-11-19"
    assert parse_posted_on("", today) is None
