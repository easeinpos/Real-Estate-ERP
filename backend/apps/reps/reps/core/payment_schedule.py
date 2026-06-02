"""The installment / payment-schedule engine — the heart of the Builders
vertical (brief §4).

Given a configurable :class:`PaymentPlan` for a booking, this builds the
ordered :class:`PaymentSchedule` of dated lines (Booking Money, N periodic
installments, optional milestones, Possession lump) and **guarantees the
schedule reconciles**: the sum of every line equals the net amount
(``standard_price - discount``). Reconciliation is the rule the brief calls
out explicitly and that the acceptance criteria check.

It is deliberately Frappe-free: the authoritative schedule is computed here as
pure data, then persisted into Frappe DocTypes and posted to the ERPNext GL by
the thin glue layer in :mod:`reps.api`. The same function powers the instant
"preview plan" call from the custom frontend.

Worked example from the reference booking ``test-0001`` (1000 sqft commercial):

    standard 1,000,000  - discount 100,000      = net 900,000
    booking money 20,000 + 29 x 30,000 (870,000) + possession 10,000 = 900,000
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from enum import Enum
from typing import Optional, Sequence

from .dates import format_human, schedule_dates, to_iso
from .money import Money, total


class LineType(str, Enum):
    BOOKING = "Booking"
    DOWN_PAYMENT = "Down Payment"
    INSTALLMENT = "Installment"
    MILESTONE = "Milestone"
    POSSESSION = "Possession"


class LineStatus(str, Enum):
    PENDING = "Pending"
    PARTIAL = "Partial"
    PAID = "Paid"
    OVERDUE = "Overdue"


class Frequency(str, Enum):
    MONTHLY = "Monthly"
    QUARTERLY = "Quarterly"
    HALF_YEARLY = "Half-Yearly"

    @property
    def months_step(self) -> int:
        return {"Monthly": 1, "Quarterly": 3, "Half-Yearly": 6}[self.value]


class ReconciliationError(ValueError):
    """Raised when explicit line amounts do not sum to the net amount."""


@dataclass(frozen=True)
class Milestone:
    label: str
    amount: Money
    due_date: date


@dataclass(frozen=True)
class PaymentPlan:
    """Inputs for generating a schedule. Amounts are :class:`Money`."""

    booking_date: date
    currency: str
    standard_price: Money
    discount: Money = None  # type: ignore[assignment]
    booking_money: Money = None  # type: ignore[assignment]
    installment_count: int = 0
    first_installment_date: Optional[date] = None
    installment_amount: Optional[Money] = None  # if None, derived to reconcile
    frequency: Frequency = Frequency.MONTHLY
    due_day: Optional[int] = None
    possession_amount: Money = None  # type: ignore[assignment]
    possession_date: Optional[date] = None
    milestones: Sequence[Milestone] = field(default_factory=tuple)
    # Where to drop any rounding remainder when deriving installment amounts.
    remainder_to: str = "last"  # "last" | "first"

    def __post_init__(self) -> None:
        zero = Money.zero(self.currency)
        # Normalize optional money fields to zero in the plan's currency.
        object.__setattr__(self, "discount", self.discount or zero)
        object.__setattr__(self, "booking_money", self.booking_money or zero)
        object.__setattr__(self, "possession_amount", self.possession_amount or zero)
        for name in ("standard_price", "discount", "booking_money", "possession_amount"):
            val: Money = getattr(self, name)
            if val.currency != self.currency:
                raise ValueError(f"{name} currency must match plan currency")
        if self.discount > self.standard_price:
            raise ValueError("Discount cannot exceed standard price")
        if self.installment_count < 0:
            raise ValueError("installment_count must be >= 0")
        if self.installment_count > 0 and self.first_installment_date is None:
            raise ValueError("first_installment_date is required when installment_count > 0")
        if not self.possession_amount.is_zero and self.possession_date is None:
            raise ValueError("possession_date is required when possession_amount > 0")

    @property
    def net_amount(self) -> Money:
        return self.standard_price - self.discount


@dataclass(frozen=True)
class ScheduleLine:
    sequence: int
    type: LineType
    label: str
    due_date: date
    due_amount: Money
    paid_amount: Money
    paid_date: Optional[date] = None
    reference: Optional[str] = None

    @property
    def outstanding(self) -> Money:
        return self.due_amount - self.paid_amount

    def status(self, as_of: date) -> LineStatus:
        out = self.outstanding
        if out.minor <= 0:
            return LineStatus.PAID
        if self.due_date < as_of:
            return LineStatus.OVERDUE
        if self.paid_amount.is_positive:
            return LineStatus.PARTIAL
        return LineStatus.PENDING


@dataclass(frozen=True)
class StatementTotals:
    total_sale: Money
    total_received: Money
    total_due_till_date: Money
    total_balance: Money


@dataclass(frozen=True)
class PaymentSchedule:
    currency: str
    lines: tuple[ScheduleLine, ...]

    @property
    def total_due(self) -> Money:
        return total((ln.due_amount for ln in self.lines), self.currency)

    @property
    def total_paid(self) -> Money:
        return total((ln.paid_amount for ln in self.lines), self.currency)

    @property
    def total_outstanding(self) -> Money:
        return self.total_due - self.total_paid

    def totals(self, as_of: date) -> StatementTotals:
        """The four summary figures shown on the Statement of Account."""
        due_till = total(
            (ln.due_amount for ln in self.lines if ln.due_date <= as_of),
            self.currency,
        )
        sale = self.total_due
        received = self.total_paid
        return StatementTotals(
            total_sale=sale,
            total_received=received,
            total_due_till_date=due_till,
            total_balance=sale - received,
        )

    def overdue_lines(self, as_of: date) -> list[ScheduleLine]:
        return [
            ln
            for ln in self.lines
            if ln.status(as_of) == LineStatus.OVERDUE
        ]

    def to_dict(self, as_of: Optional[date] = None) -> dict:
        """Serialize for the API boundary / document templates."""
        as_of = as_of or date.today()
        return {
            "currency": self.currency,
            "lines": [
                {
                    "sequence": ln.sequence,
                    "type": ln.type.value,
                    "label": ln.label,
                    "due_date": to_iso(ln.due_date),
                    "due_date_human": format_human(ln.due_date),
                    "due_amount": ln.due_amount.format(),
                    "due_amount_minor": ln.due_amount.minor,
                    "paid_amount": ln.paid_amount.format(),
                    "paid_date": to_iso(ln.paid_date) if ln.paid_date else None,
                    "reference": ln.reference,
                    "outstanding": ln.outstanding.format(),
                    "status": ln.status(as_of).value,
                }
                for ln in self.lines
            ],
            "totals": _totals_to_dict(self.totals(as_of)),
        }


def _totals_to_dict(t: StatementTotals) -> dict:
    return {
        "total_sale": t.total_sale.format(),
        "total_received": t.total_received.format(),
        "total_due_till_date": t.total_due_till_date.format(),
        "total_balance": t.total_balance.format(),
    }


def generate_schedule(plan: PaymentPlan) -> PaymentSchedule:
    """Build the reconciled schedule for ``plan``.

    If ``installment_amount`` is given, the total of all lines must equal the
    net amount or :class:`ReconciliationError` is raised. If it is omitted, the
    per-installment amount is *derived* so the schedule reconciles exactly, with
    any remainder placed on the first or last installment per ``remainder_to``.
    """
    currency = plan.currency
    zero = Money.zero(currency)
    net = plan.net_amount

    fixed = plan.booking_money + plan.possession_amount
    fixed = fixed + total((m.amount for m in plan.milestones), currency)
    installments_total = net - fixed

    if plan.installment_count > 0 and installments_total.minor < 0:
        raise ReconciliationError(
            "Booking + possession + milestones exceed the net amount"
        )

    # Determine each installment's amount.
    if plan.installment_count == 0:
        per_installment: list[Money] = []
    elif plan.installment_amount is not None:
        explicit_total = plan.installment_amount.times(plan.installment_count)
        if explicit_total != installments_total:
            raise ReconciliationError(
                "Installments "
                f"({plan.installment_count} x {plan.installment_amount.format()}"
                f" = {explicit_total.format()}) do not reconcile to the required "
                f"{installments_total.format()} {currency}"
            )
        per_installment = [plan.installment_amount] * plan.installment_count
    else:
        per_installment = installments_total.allocate(plan.installment_count)
        # allocate() places any rounding remainder on the *last* parts; reverse
        # the spread when the caller wants the odd minor units up front instead.
        if plan.remainder_to == "first":
            per_installment = list(reversed(per_installment))

    # Build the lines.
    raw: list[tuple[LineType, str, date, Money]] = []
    if plan.booking_money.is_positive:
        raw.append((LineType.BOOKING, "Booking Money", plan.booking_date, plan.booking_money))

    if plan.installment_count > 0:
        due_dates = schedule_dates(
            plan.first_installment_date,  # validated non-None above
            plan.installment_count,
            months_step=plan.frequency.months_step,
            day_of_month=plan.due_day,
        )
        for i, (d, amt) in enumerate(zip(due_dates, per_installment), start=1):
            raw.append((LineType.INSTALLMENT, f"Installment {i}", d, amt))

    for m in plan.milestones:
        raw.append((LineType.MILESTONE, m.label, m.due_date, m.amount))

    if plan.possession_amount.is_positive:
        raw.append(
            (LineType.POSSESSION, "Possession", plan.possession_date, plan.possession_amount)
        )

    # Order by due date; ties keep insertion order (booking before installment).
    raw.sort(key=lambda r: (r[2], 0))

    lines = tuple(
        ScheduleLine(
            sequence=i,
            type=t,
            label=label,
            due_date=d,
            due_amount=amt,
            paid_amount=zero,
        )
        for i, (t, label, d, amt) in enumerate(raw, start=1)
    )

    schedule = PaymentSchedule(currency=currency, lines=lines)

    # Final guard: the whole schedule must reconcile to net to the last unit.
    if schedule.total_due != net:
        raise ReconciliationError(
            f"Schedule total {schedule.total_due.format()} != net {net.format()}"
        )
    return schedule


def reschedule(
    schedule: PaymentSchedule, new_plan: PaymentPlan
) -> PaymentSchedule:
    """Regenerate a schedule, carrying forward amounts already paid.

    Used for the approved "rescheduling with full history" workflow (§4.1).
    Paid amounts are re-applied to the new lines oldest-first so the customer
    never loses credit for money already received.
    """
    fresh = generate_schedule(new_plan)
    paid = schedule.total_paid
    if paid.is_zero:
        return fresh
    new_lines = list(fresh.lines)
    remaining = paid
    for i, ln in enumerate(new_lines):
        if remaining.minor <= 0:
            break
        take = min(ln.due_amount, remaining)
        new_lines[i] = replace(ln, paid_amount=take)
        remaining = remaining - take
    return PaymentSchedule(currency=fresh.currency, lines=tuple(new_lines))
