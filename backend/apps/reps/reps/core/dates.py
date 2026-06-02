"""Calendar helpers for building installment due dates.

Kept separate and Frappe-free so the month-stepping logic (which has to handle
short months, leap years and a fixed "due day of month") is independently
testable. Dates are plain :class:`datetime.date` values; ISO strings are used
at the API boundary.
"""

from __future__ import annotations

import calendar
from datetime import date

_MONTHS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def last_day_of_month(year: int, month: int) -> int:
    return calendar.monthrange(year, month)[1]


def add_months(d: date, months: int, *, day_of_month: int | None = None) -> date:
    """Add ``months`` to ``d``, optionally pinning to a fixed ``day_of_month``.

    The day is clamped to the target month's length, so stepping a "due day"
    of 31 through February yields the 28th/29th rather than raising.
    """
    total = d.month - 1 + months
    year = d.year + total // 12
    month = total % 12 + 1
    target_day = day_of_month if day_of_month is not None else d.day
    day = min(target_day, last_day_of_month(year, month))
    return date(year, month, day)


def schedule_dates(
    first_due: date,
    count: int,
    *,
    months_step: int = 1,
    day_of_month: int | None = None,
) -> list[date]:
    """Generate ``count`` due dates starting at ``first_due``.

    ``months_step`` controls the cadence (1 = monthly, 3 = quarterly,
    6 = half-yearly). ``day_of_month`` defaults to the day of ``first_due``.
    """
    if count < 0:
        raise ValueError("count must be >= 0")
    pin = day_of_month if day_of_month is not None else first_due.day
    return [
        add_months(first_due, i * months_step, day_of_month=pin) for i in range(count)
    ]


def to_iso(d: date) -> str:
    return d.isoformat()


def from_iso(value: str) -> date:
    return date.fromisoformat(value)


def format_human(d: date) -> str:
    """Render like the reference schedule, e.g. ``10-Sep-2028``."""
    return f"{d.day:02d}-{_MONTHS[d.month - 1]}-{d.year}"
