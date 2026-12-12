"""Test B1 của riêng tôi: router phải giữ nguyên cohort của session đang mở."""

from lab.canary import StickyRouter

SESSIONS = [f"ticket-{i}" for i in range(300)]


def test_ramp_up_never_changes_open_sessions():
    r = StickyRouter()
    r.set_percent(5)
    before = {s: r.assign(s) for s in SESSIONS}
    for pct in (25, 50, 100, 0):  # tăng rồi hạ tỉ lệ
        r.set_percent(pct)
        assert {s: r.assign(s) for s in SESSIONS} == before  # bốc thăm lại mỗi lượt sẽ làm test này fail


def test_new_sessions_follow_current_percent_only():
    r = StickyRouter()
    r.set_percent(100)
    assert r.assign("new-a") == "canary"
    r.set_percent(0)
    assert r.assign("new-b") == "stable" and r.assign("new-a") == "canary"


def test_abort_drains_canary_sessions_and_routes_new_to_stable():
    r = StickyRouter()
    r.set_percent(100)
    for s in ("b", "a", "c"):
        r.assign(s)
    assert r.abort() == ["a", "b", "c"]          # sắp xếp tăng dần
    assert r.assign("a") == "canary"              # session cũ được drain, không bị đổi giữa chừng
    r.set_percent(100)
    assert r.assign("fresh") == "stable"          # abort rồi thì session mới luôn stable


def test_end_session_releases_assignment():
    r = StickyRouter()
    r.set_percent(100)
    assert r.assign("x") == "canary"
    r.end_session("x")
    r.set_percent(0)
    assert r.assign("x") == "stable"
