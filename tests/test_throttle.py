from crawler.http import MIN_GAP_PER_HOST, throttle_key
from crawler.models import Company
from crawler.run import pick_ats


def test_all_workday_tenants_share_one_throttle():
    a = throttle_key("https://adobe.wd5.myworkdayjobs.com/wday/cxs/adobe/x/jobs")
    b = throttle_key("https://citi.wd5.myworkdayjobs.com/wday/cxs/citi/2/jobs")
    assert a == b
    assert a[0] == "myworkdayjobs.com"


def test_other_hosts_are_throttled_separately():
    assert throttle_key("https://api.lever.co/v0/postings/cred") == ("api.lever.co", MIN_GAP_PER_HOST)


def _companies() -> list[Company]:
    return [
        Company("Adobe", "u", "workday", "adobe.wd5.myworkdayjobs.com/x"),
        Company("Stripe", "u", "greenhouse", "stripe"),
        Company("CRED", "u", "lever", "cred"),
    ]


def _names(cs: list[Company]) -> list[str]:
    return [c.name for c in cs]


def test_pick_ats_default_crawls_everything():
    now, later = pick_ats(_companies())
    assert _names(now) == ["Adobe", "Stripe", "CRED"] and later == []


def test_github_skips_workday():
    now, later = pick_ats(_companies(), skip=["workday"])
    assert _names(now) == ["Stripe", "CRED"]
    assert _names(later) == ["Adobe"]


def test_pc_crawls_only_workday():
    now, later = pick_ats(_companies(), only=["workday"])
    assert _names(now) == ["Adobe"]
    assert _names(later) == ["Stripe", "CRED"]
