from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

import pytest

from app.services.reminder_time import (
    calculate_next_run,
    normalize_recurrence_rule,
    quiet_hours_end,
)


def test_default_recurrence_interval_is_normalized():
    assert normalize_recurrence_rule("freq=daily") == "FREQ=DAILY;INTERVAL=1"


def test_unsupported_recurrence_rule_is_rejected():
    with pytest.raises(ValueError):
        normalize_recurrence_rule("FREQ=HOURLY;INTERVAL=1")


def test_daily_next_run_preserves_karachi_local_time():
    original = datetime(2026, 12, 27, 9, 0, tzinfo=UTC)
    next_run = calculate_next_run(
        original,
        "FREQ=DAILY;INTERVAL=1",
        "Asia/Karachi",
    )
    local_next = next_run.astimezone(ZoneInfo("Asia/Karachi"))
    assert local_next == datetime(2026, 12, 28, 14, 0, tzinfo=ZoneInfo("Asia/Karachi"))


def test_monthly_next_run_clamps_short_month_and_keeps_anchor_day():
    original = datetime(2026, 1, 31, 10, 0, tzinfo=UTC)
    rule = normalize_recurrence_rule("FREQ=MONTHLY", anchor_day=31)
    february = calculate_next_run(original, rule, "UTC")
    march = calculate_next_run(february, rule, "UTC")
    assert february == datetime(2026, 2, 28, 10, 0, tzinfo=UTC)
    assert march == datetime(2026, 3, 31, 10, 0, tzinfo=UTC)


def test_overnight_quiet_hours_defer_until_morning():
    zone = ZoneInfo("Asia/Karachi")
    local_now = datetime(2026, 12, 27, 23, 0, tzinfo=zone)
    result = quiet_hours_end(local_now, time(22, 0), time(7, 0))
    assert result == datetime(2026, 12, 28, 7, 0, tzinfo=zone)


def test_time_outside_quiet_hours_is_not_deferred():
    zone = ZoneInfo("Asia/Karachi")
    local_now = datetime(2026, 12, 27, 12, 0, tzinfo=zone)
    assert quiet_hours_end(local_now, time(22, 0), time(7, 0)) is None
