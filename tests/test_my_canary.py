"""Tests riêng cho Bonus B1: StickyRouter."""

from lab.canary import StickyRouter


def test_sticky_assignment_when_percent_increases():
    router = StickyRouter(salt="test-salt")
    # Tìm một session có bucket trong khoảng [10, 50)
    sid = next(f"sess-{i}" for i in range(1000) if 10 <= router.bucket(f"sess-{i}") < 50)

    router.set_percent(5)
    assert router.assign(sid) == "stable"

    # Tăng tỉ lệ canary lên 60%: session đã mở vẫn phải giữ nguyên "stable"
    router.set_percent(60)
    assert router.assign(sid) == "stable"

    # Session mới khác có bucket < 60 mới được vào "canary"
    new_sid = next(f"new-{i}" for i in range(1000) if router.bucket(f"new-{i}") < 60)
    assert router.assign(new_sid) == "canary"


def test_abort_drains_existing_canary_and_routes_new_to_stable():
    router = StickyRouter(salt="test-abort")
    router.set_percent(50)

    canary_sids = []
    for i in range(50):
        sid = f"s-{i}"
        if router.assign(sid) == "canary":
            canary_sids.append(sid)
    assert canary_sids

    drained = router.abort()
    assert drained == sorted(canary_sids)
    assert router.aborted is True
    assert router.canary_percent == 0

    # Session đang ở canary vẫn giữ cohort cũ để drain có kiểm soát
    assert router.assign(canary_sids[0]) == "canary"

    # Session mới sau abort luôn đi stable
    assert router.assign("brand-new-session") == "stable"
