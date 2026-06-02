"""Notices & recovery automation (brief §6).

A configurable ladder driven by the payment schedule: once an installment is
overdue, escalate Demand -> Reminder -> Final based on how many days it has
been outstanding, then flag eligibility for the (approval-gated) cancellation
workflow. Defaults follow the Pakistan T&C cadence referenced in the brief
(15-day demand, 30-day reminder, final before cancellation).

Pure logic: given the schedule, a config and "as of" date, it returns the
notices that *should* be sent. The glue layer is responsible for dedup against
already-sent notices, rendering templates, and dispatch via
print/email/SMS/WhatsApp.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum, IntEnum

from .money import Money, total
from .payment_schedule import LineStatus, PaymentSchedule


class NoticeLevel(IntEnum):
    DEMAND = 1
    REMINDER = 2
    FINAL = 3


class NoticeOutcome(str, Enum):
    NOTICE = "Notice"
    CANCELLATION_ELIGIBLE = "Cancellation Eligible"


@dataclass(frozen=True)
class NoticeConfig:
    demand_after_days: int = 15
    reminder_after_days: int = 30
    final_after_days: int = 45
    cancellation_after_days: int = 60

    def __post_init__(self) -> None:
        seq = [
            self.demand_after_days,
            self.reminder_after_days,
            self.final_after_days,
            self.cancellation_after_days,
        ]
        if any(b <= a for a, b in zip(seq, seq[1:])):
            raise ValueError("Notice thresholds must strictly increase")

    def level_for(self, days_overdue: int) -> NoticeLevel | None:
        if days_overdue >= self.final_after_days:
            return NoticeLevel.FINAL
        if days_overdue >= self.reminder_after_days:
            return NoticeLevel.REMINDER
        if days_overdue >= self.demand_after_days:
            return NoticeLevel.DEMAND
        return None


@dataclass(frozen=True)
class NoticeRecommendation:
    outcome: NoticeOutcome
    level: NoticeLevel | None
    as_of: date
    days_overdue_max: int
    outstanding: Money
    overdue_sequences: tuple[int, ...]


def evaluate(
    schedule: PaymentSchedule,
    as_of: date,
    config: NoticeConfig | None = None,
) -> NoticeRecommendation | None:
    """Return the single highest-severity action due for this booking, or None.

    Notices escalate on the *most overdue* line, but the outstanding amount and
    sequence list cover **all** overdue lines so the rendered notice shows the
    full breakdown the customer owes (brief §6).
    """
    config = config or NoticeConfig()
    overdue = [
        ln for ln in schedule.lines if ln.status(as_of) == LineStatus.OVERDUE
    ]
    if not overdue:
        return None

    days = [(as_of - ln.due_date).days for ln in overdue]
    max_days = max(days)
    outstanding = total((ln.outstanding for ln in overdue), schedule.currency)
    sequences = tuple(ln.sequence for ln in overdue)

    if max_days >= config.cancellation_after_days:
        return NoticeRecommendation(
            outcome=NoticeOutcome.CANCELLATION_ELIGIBLE,
            level=NoticeLevel.FINAL,
            as_of=as_of,
            days_overdue_max=max_days,
            outstanding=outstanding,
            overdue_sequences=sequences,
        )

    level = config.level_for(max_days)
    if level is None:
        return None
    return NoticeRecommendation(
        outcome=NoticeOutcome.NOTICE,
        level=level,
        as_of=as_of,
        days_overdue_max=max_days,
        outstanding=outstanding,
        overdue_sequences=sequences,
    )
