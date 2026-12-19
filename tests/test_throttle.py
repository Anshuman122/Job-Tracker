from crawler.http import MIN_GAP_PER_HOST, throttle_key
from crawler.models import Company
from crawler.run import RUN_EVERY_SECONDS, WORKDAY_PER_RUN, workday_turn


def test_all_workday_tenants_share_one_throttle():
    a = throttle_key("https://adobe.wd5.myworkdayjobs.com/wday/cxs/adobe/x/jobs")
    b = throttle_key("https://citi.wd5.myworkdayjobs.com/wday/cxs/citi/2/jobs")
    assert a == b
    assert a[0] == "myworkdayjobs.com"


def test_other_hosts_are_throttled_separately():
    assert throttle_key("https://api.lever.co/v0/postings/cred") == ("api.lever.co", MIN_GAP_PER_HOST)


def _companies(n_workday: int, n_other: int = 3) -> list[Company]:
    wd = [Company(f"W{i:03}", "u", "workday", f"t{i}.wd1.myworkdayjobs.com/x") for i in range(n_workday)]
    other = [Company(f"G{i}", "u", "greenhouse", f"g{i}") for i in range(n_other)]
    return wd + other


def test_few_workday_companies_all_crawl_every_run():
    ready = _companies(WORKDAY_PER_RUN)
    now, later = workday_turn(ready, now=0)
    assert now == ready and later == []


def test_workday_split_covers_every_company_once_per_cycle():
    ready = _companies(WORKDAY_PER_RUN * 3 + 5)  # needs 4 slots
    seen: list[str] = []
    for run in range(4):
        now, later = workday_turn(ready, now=run * RUN_EVERY_SECONDS)
        wd_now = [c.name for c in now if c.ats == "workday"]
        assert len(wd_now) <= WORKDAY_PER_RUN
        assert {c.name for c in now if c.ats == "greenhouse"} == {"G0", "G1", "G2"}  # never skipped
        assert len(now) + len(later) == len(ready)
        seen += wd_now
    assert sorted(seen) == sorted(c.name for c in ready if c.ats == "workday")
