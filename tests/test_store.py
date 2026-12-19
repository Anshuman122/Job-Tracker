from datetime import datetime, timezone

from crawler.models import Job
from crawler.notify import build_messages
from crawler.store import merge

T1 = datetime(2026, 12, 18, tzinfo=timezone.utc)
T2 = datetime(2026, 12, 19, tzinfo=timezone.utc)


def j(uid, company="A", title="Software Engineer"):
    return Job(uid=uid, company=company, title=title, location="India", url=f"https://x/{uid}", source="t")


def test_first_run_sends_no_alerts():
    r = merge(None, {"A": [j("1"), j("2")]}, set(), {"A"}, now=T1)
    assert r.first_run and r.changed
    assert len(r.jobs) == 2 and r.new == []
    assert all(x.first_seen == T1.isoformat(timespec="seconds") for x in r.jobs)


def test_new_closed_and_first_seen_kept():
    prev = merge(None, {"A": [j("1"), j("2")]}, set(), {"A"}, now=T1).jobs
    r = merge(prev, {"A": [j("2"), j("3")]}, set(), {"A"}, now=T2)
    assert [x.uid for x in r.new] == ["3"]
    assert [x.uid for x in r.closed] == ["1"]
    by_uid = {x.uid: x for x in r.jobs}
    assert by_uid["2"].first_seen == T1.isoformat(timespec="seconds")
    assert by_uid["3"].first_seen == T2.isoformat(timespec="seconds")
    assert r.jobs[0].uid == "3"  # newest first


def test_changed_details_are_saved():
    prev = merge(None, {"A": [j("1")]}, set(), {"A"}, now=T1).jobs
    assert not merge(prev, {"A": [j("1")]}, set(), {"A"}, now=T2).changed
    renamed = merge(prev, {"A": [j("1", title="Software Engineer II")]}, set(), {"A"}, now=T2)
    assert renamed.changed and renamed.updated == 1 and renamed.new == []


def test_failed_company_keeps_old_jobs():
    prev = merge(None, {"A": [j("1")], "B": [j("b1", "B")]}, set(), {"A", "B"}, now=T1).jobs
    r = merge(prev, {"A": [j("1")]}, {"B"}, {"A", "B"}, now=T2)
    assert {x.uid for x in r.jobs} == {"1", "b1"}
    assert not r.changed


def test_removed_company_is_dropped():
    prev = merge(None, {"A": [j("1")], "B": [j("b1", "B")]}, set(), {"A", "B"}, now=T1).jobs
    r = merge(prev, {"A": [j("1")]}, set(), {"A"}, now=T2)
    assert {x.uid for x in r.jobs} == {"1"}


def test_telegram_messages_split_and_escape():
    jobs = [j(str(i), title=f"Engineer <{i}> & co") for i in range(40)]
    msgs = build_messages(jobs, "https://dash")
    assert msgs and all(len(m) <= 4096 for m in msgs)
    text = "\n".join(msgs)
    assert "&lt;0&gt; &amp; co" in text
    assert "aur 15 jobs dashboard pe" in text
    assert build_messages([]) == []
