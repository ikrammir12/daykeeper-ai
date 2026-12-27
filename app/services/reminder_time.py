"""Timezone and recurrence helpers used by the reminder engine."""

import calendar
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


DEFAULT_TIMEZONE = "Asia/Karachi"
SUPPORTED_FREQUENCIES = {"DAILY", "WEEKLY", "MONTHLY"}


def validate_timezone(timezone_name: str) -> str:
    try:
        ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError(f"Unknown timezone: {timezone_name}") from error
    return timezone_name


def require_aware(value: datetime, field_name: str = "datetime") -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must include timezone information")
    return value


def normalize_recurrence_rule(
    rule: str | None,
    anchor_day: int | None = None,
) -> str | None:
    """Accept a deliberately small, predictable RRULE subset."""
    if rule is None:
        return None

    values: dict[str, str] = {}
    for part in rule.split(";"):
        if "=" not in part:
            raise ValueError("Recurrence rules must use KEY=VALUE pairs")
        key, value = part.split("=", 1)
        key = key.strip().upper()
        value = value.strip().upper()
        if key in values or not key or not value:
            raise ValueError("Invalid recurrence rule")
        values[key] = value

    if set(values) - {"FREQ", "INTERVAL", "BYMONTHDAY"}:
        raise ValueError("Supported recurrence fields are FREQ, INTERVAL, and BYMONTHDAY")

    frequency = values.get("FREQ", "")
    if frequency not in SUPPORTED_FREQUENCIES:
        raise ValueError("FREQ must be DAILY, WEEKLY, or MONTHLY")

    try:
        interval = int(values.get("INTERVAL", "1"))
    except ValueError as error:
        raise ValueError("INTERVAL must be a positive integer") from error
    if not 1 <= interval <= 365:
        raise ValueError("INTERVAL must be between 1 and 365")

    month_day = values.get("BYMONTHDAY")
    if month_day is not None:
        if frequency != "MONTHLY":
            raise ValueError("BYMONTHDAY can only be used with FREQ=MONTHLY")
        try:
            month_day_number = int(month_day)
        except ValueError as error:
            raise ValueError("BYMONTHDAY must be between 1 and 31") from error
        if not 1 <= month_day_number <= 31:
            raise ValueError("BYMONTHDAY must be between 1 and 31")
        month_day = str(month_day_number)
    elif frequency == "MONTHLY" and anchor_day is not None:
        if not 1 <= anchor_day <= 31:
            raise ValueError("Monthly anchor day must be between 1 and 31")
        month_day = str(anchor_day)

    normalized = f"FREQ={frequency};INTERVAL={interval}"
    if month_day is not None:
        normalized += f";BYMONTHDAY={month_day}"
    return normalized


def calculate_next_run(
    current_due_at: datetime,
    recurrence_rule: str,
    timezone_name: str,
) -> datetime:
    """Return the next occurrence, preserving local wall-clock time."""
    require_aware(current_due_at, "due_at")
    normalized = normalize_recurrence_rule(recurrence_rule)
    if normalized is None:
        raise ValueError("A recurrence rule is required")

    parts = dict(item.split("=", 1) for item in normalized.split(";"))
    frequency = parts["FREQ"]
    interval = int(parts["INTERVAL"])
    zone = ZoneInfo(validate_timezone(timezone_name))
    local_due = current_due_at.astimezone(zone)

    if frequency == "DAILY":
        next_local = local_due + timedelta(days=interval)
    elif frequency == "WEEKLY":
        next_local = local_due + timedelta(weeks=interval)
    else:
        absolute_month = local_due.year * 12 + (local_due.month - 1) + interval
        year, month_zero_based = divmod(absolute_month, 12)
        month = month_zero_based + 1
        anchor_day = int(parts.get("BYMONTHDAY", str(local_due.day)))
        day = min(anchor_day, calendar.monthrange(year, month)[1])
        next_local = datetime(
            year,
            month,
            day,
            local_due.hour,
            local_due.minute,
            local_due.second,
            local_due.microsecond,
            tzinfo=zone,
        )

    return next_local.astimezone(UTC)


def quiet_hours_end(
    local_now: datetime,
    quiet_start: time,
    quiet_end: time,
) -> datetime | None:
    """Return the local datetime when quiet hours finish, or None if not quiet."""
    current_time = local_now.timetz().replace(tzinfo=None)
    if quiet_start == quiet_end:
        return None  # Equal endpoints mean quiet hours are disabled.

    if quiet_start < quiet_end:
        is_quiet = quiet_start <= current_time < quiet_end
        end_date = local_now.date()
    else:
        is_quiet = current_time >= quiet_start or current_time < quiet_end
        end_date = (
            local_now.date() + timedelta(days=1)
            if current_time >= quiet_start
            else local_now.date()
        )

    if not is_quiet:
        return None

    return datetime.combine(end_date, quiet_end, tzinfo=local_now.tzinfo)
