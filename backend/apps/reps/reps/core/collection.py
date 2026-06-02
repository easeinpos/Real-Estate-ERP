"""Payment collection & allocation (brief §4.3).

When an accounts officer records a payment against a booking, the money has to
be allocated onto the outstanding schedule lines, the line outstanding reduced,
and a breakdown produced so the glue layer can (a) post one ERPNext Payment
Entry to the GL and (b) render the "Transaction Successful" e-receipt.

Supported, per the brief:
  * partial payment (less than a line's outstanding),
  * advance payment (more than the current line — spills onto later lines),
  * allocation across multiple installments in one go,
  * over-payment leaving an unallocated credit on the booking.

Allocation is oldest-due-first by default, or pinned to a specific line.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from enum import Enum
from typing import Optional

from .money import Money
from .payment_schedule import PaymentSchedule, ScheduleLine


class PaymentMode(str, Enum):
    CASH = "Cash"
    BANK = "Bank"
    ONLINE_TRANSFER = "Online Transfer"
    CHEQUE = "Cheque"


@dataclass(frozen=True)
class Payment:
    amount: Money
    received_on: date
    mode: PaymentMode
    reference: Optional[str] = None
    bank_account: Optional[str] = None
    # Optionally force allocation onto one schedule line (by sequence).
    target_sequence: Optional[int] = None


@dataclass(frozen=True)
class Allocation:
    sequence: int
    label: str
    amount: Money


@dataclass(frozen=True)
class AllocationResult:
    schedule: PaymentSchedule
    allocations: tuple[Allocation, ...]
    unallocated_credit: Money

    @property
    def allocated_total(self) -> Money:
        currency = self.schedule.currency
        acc = Money.zero(currency)
        for a in self.allocations:
            acc = acc + a.amount
        return acc


def apply_payment(schedule: PaymentSchedule, payment: Payment) -> AllocationResult:
    """Allocate ``payment`` onto ``schedule`` and return the updated schedule.

    The input schedule is not mutated; a new :class:`PaymentSchedule` is
    returned so callers can diff/commit atomically.
    """
    if payment.amount.currency != schedule.currency:
        raise ValueError("Payment currency must match schedule currency")
    if not payment.amount.is_positive:
        raise ValueError("Payment amount must be positive")

    lines = list(schedule.lines)
    remaining = payment.amount
    allocations: list[Allocation] = []

    if payment.target_sequence is not None:
        order = [i for i, ln in enumerate(lines) if ln.sequence == payment.target_sequence]
        if not order:
            raise ValueError(f"No schedule line with sequence {payment.target_sequence}")
    else:
        # Oldest outstanding first; stable by (due_date, sequence).
        order = sorted(
            (i for i, ln in enumerate(lines) if ln.outstanding.is_positive),
            key=lambda i: (lines[i].due_date, lines[i].sequence),
        )

    for idx in order:
        if remaining.minor <= 0:
            break
        ln = lines[idx]
        outstanding = ln.outstanding
        if not outstanding.is_positive:
            continue
        take = outstanding if remaining >= outstanding else remaining
        lines[idx] = _apply_to_line(ln, take, payment)
        allocations.append(Allocation(ln.sequence, ln.label, take))
        remaining = remaining - take

    new_schedule = PaymentSchedule(currency=schedule.currency, lines=tuple(lines))
    return AllocationResult(
        schedule=new_schedule,
        allocations=tuple(allocations),
        unallocated_credit=remaining,
    )


def _apply_to_line(line: ScheduleLine, amount: Money, payment: Payment) -> ScheduleLine:
    new_paid = line.paid_amount + amount
    # Record the most recent payment's metadata against the line.
    return replace(
        line,
        paid_amount=new_paid,
        paid_date=payment.received_on,
        reference=payment.reference or line.reference,
    )
