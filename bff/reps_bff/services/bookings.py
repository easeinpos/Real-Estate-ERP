"""Booking, collection and statement logic.

All money math is delegated to the proven ``reps.core`` engine (ADR-0003); this
module just maps between stored bookings and the engine's value objects, applies
permissions/record-scoping, and records audit + (simulated) GL postings.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from reps.api.bookings import plan_from_payload  # pure helper (no frappe at import)
from reps.core.collection import Payment, PaymentMode, apply_payment
from reps.core.money import Money
from reps.core.notices import NoticeConfig, evaluate
from reps.core.payment_schedule import (
    LineType,
    PaymentSchedule,
    ScheduleLine,
    generate_schedule,
)

from ..backend.base import Booking
from ..context import RequestContext
from ..errors import BadRequest, Conflict, NotFound, ValidationError

_MONEY_FIELDS = (
    "standard_price",
    "discount",
    "booking_money",
    "installment_amount",
    "possession_amount",
)


def _normalize_plan(plan: dict) -> dict:
    """Stringify money fields so JSON ints/floats become exact Decimals.

    (``Money.of`` rejects float to avoid importing rounding error.)
    """
    out = dict(plan)
    for field in _MONEY_FIELDS:
        if out.get(field) is not None and not isinstance(out[field], dict):
            out[field] = str(out[field])
    if out.get("milestones"):
        out["milestones"] = [
            {**m, "amount": str(m["amount"])} for m in out["milestones"]
        ]
    return out


def _build_plan(plan_payload: dict):
    try:
        return plan_from_payload(_normalize_plan(plan_payload))
    except (KeyError, TypeError) as exc:
        raise BadRequest(f"Invalid plan payload: {exc}") from exc
    except ValueError as exc:
        # Plan-construction validation failures from the engine.
        raise ValidationError(str(exc)) from exc


def _safe_generate(plan):
    """Generate a schedule, mapping engine ValueError/ReconciliationError -> 422."""
    try:
        return generate_schedule(plan)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc


# --------------------------------------------------------------------------
# Schedule <-> storage mapping
# --------------------------------------------------------------------------
def _lines_to_stored(schedule: PaymentSchedule) -> list[dict]:
    return [
        {
            "sequence": ln.sequence,
            "type": ln.type.value,
            "label": ln.label,
            "due_date": ln.due_date.isoformat(),
            "due_minor": ln.due_amount.minor,
            "paid_minor": ln.paid_amount.minor,
            "paid_date": ln.paid_date.isoformat() if ln.paid_date else None,
            "reference": ln.reference,
        }
        for ln in schedule.lines
    ]


def schedule_for(b: Booking) -> PaymentSchedule:
    """Public accessor used by the document renderer."""
    return _schedule_from_booking(b)


def _schedule_from_booking(b: Booking) -> PaymentSchedule:
    lines = tuple(
        ScheduleLine(
            sequence=ln["sequence"],
            type=LineType(ln["type"]),
            label=ln["label"],
            due_date=date.fromisoformat(ln["due_date"]),
            due_amount=Money(ln["due_minor"], b.currency),
            paid_amount=Money(ln["paid_minor"], b.currency),
            paid_date=date.fromisoformat(ln["paid_date"]) if ln["paid_date"] else None,
            reference=ln.get("reference"),
        )
        for ln in b.lines
    )
    return PaymentSchedule(currency=b.currency, lines=lines)


# --------------------------------------------------------------------------
# Operations
# --------------------------------------------------------------------------
def preview(plan_payload: dict) -> dict:
    """Instant, side-effect-free schedule preview for the booking form."""
    return _safe_generate(_build_plan(plan_payload)).to_dict()


def create_booking(ctx: RequestContext, payload: dict) -> dict:
    store = ctx.require_tenant()
    customer = store.get_customer(payload.get("customer_id", ""))
    project = store.get_project(payload.get("project_id", ""))
    unit = store.get_unit(payload.get("unit_id", ""))
    if not customer or not project or not unit:
        raise BadRequest("customer_id, project_id and unit_id must reference existing records")
    if unit.status not in ("Available", "Token"):
        raise Conflict(f"Unit {unit.unit_no} is not available (status: {unit.status})")

    plan = _build_plan(payload["plan"])
    schedule = _safe_generate(plan)

    booking = Booking(
        id=store.next_id("BK"),
        tenant_id=store.tenant_id,
        booking_no=payload.get("booking_no") or store.next_id("BOOK"),
        customer_id=customer.id,
        project_id=project.id,
        unit_id=unit.id,
        currency=plan.currency,
        standard_minor=plan.standard_price.minor,
        discount_minor=plan.discount.minor,
        net_minor=schedule.total_due.minor,
        status="Active",
        plan=_normalize_plan(payload["plan"]),
        lines=_lines_to_stored(schedule),
        created_on=date.today().isoformat(),
        created_by=ctx.actor,
    )
    store.create_booking(booking)

    unit.status = "Booked"
    store.update_unit(unit)

    ctx.audit(
        "booking.create",
        target=booking.id,
        booking_no=booking.booking_no,
        net=schedule.total_due.format(),
        unit=unit.unit_no,
    )
    return view(ctx, booking)


def record_payment(ctx: RequestContext, booking_id: str, payload: dict) -> dict:
    store = ctx.require_tenant()
    booking = store.get_booking(booking_id)
    if booking is None:
        raise NotFound("Booking not found")

    schedule = _schedule_from_booking(booking)
    try:
        pay = Payment(
            amount=Money.of(str(payload["amount"]), booking.currency),
            received_on=date.fromisoformat(payload["received_on"]),
            mode=PaymentMode(payload["mode"]),
            reference=payload.get("reference"),
            bank_account=payload.get("bank_account"),
            target_sequence=payload.get("target_sequence"),
        )
    except (KeyError, ValueError) as exc:
        raise BadRequest(f"Invalid payment: {exc}") from exc

    result = apply_payment(schedule, pay)
    booking.lines = _lines_to_stored(result.schedule)

    # Simulate the single ERPNext Payment Entry posting (FrappeBackend posts real).
    gl_ref = store.next_id("PE")
    booking.payments.append(
        {
            "amount_minor": pay.amount.minor,
            "mode": pay.mode.value,
            "received_on": pay.received_on.isoformat(),
            "reference": pay.reference,
            "bank_account": pay.bank_account,
            "gl_ref": gl_ref,
            "allocations": [
                {"sequence": a.sequence, "label": a.label, "amount_minor": a.amount.minor}
                for a in result.allocations
            ],
        }
    )
    if result.schedule.total_outstanding.is_zero:
        booking.status = "Completed"
    store.update_booking(booking)

    ctx.audit(
        "payment.record",
        target=booking.id,
        amount=pay.amount.format(),
        mode=pay.mode.value,
        gl_ref=gl_ref,
    )

    customer = store.get_customer(booking.customer_id)
    return {
        "status": "Transaction Successful",
        "booking_no": booking.booking_no,
        "customer": customer.name if customer else "",
        "amount": pay.amount.format(with_symbol=True),
        "mode": pay.mode.value,
        "reference": pay.reference,
        "received_on": pay.received_on.isoformat(),
        "payment_entry": gl_ref,
        "allocations": [
            {"label": a.label, "amount": a.amount.format()} for a in result.allocations
        ],
        "unallocated_credit": result.unallocated_credit.format(),
        "booking_status": booking.status,
    }


def statement(ctx: RequestContext, booking_id: str, as_of: Optional[str] = None) -> dict:
    store = ctx.require_tenant()
    booking = store.get_booking(booking_id)
    if booking is None:
        raise NotFound("Booking not found")
    ctx.require_own_customer(booking.customer_id)
    schedule = _schedule_from_booking(booking)
    as_of_date = date.fromisoformat(as_of) if as_of else date.today()
    return {
        "booking": _header(ctx, booking),
        "schedule": schedule.to_dict(as_of=as_of_date),
    }


def notices(ctx: RequestContext, booking_id: str) -> dict:
    store = ctx.require_tenant()
    booking = store.get_booking(booking_id)
    if booking is None:
        raise NotFound("Booking not found")
    schedule = _schedule_from_booking(booking)
    rec = evaluate(schedule, date.today(), NoticeConfig())
    if rec is None:
        return {"due": False}
    return {
        "due": True,
        "outcome": rec.outcome.value,
        "level": rec.level.name if rec.level else None,
        "days_overdue": rec.days_overdue_max,
        "outstanding": rec.outstanding.format(),
        "overdue_sequences": list(rec.overdue_sequences),
    }


# --------------------------------------------------------------------------
# Views
# --------------------------------------------------------------------------
def _header(ctx: RequestContext, b: Booking) -> dict:
    store = ctx.store
    customer = store.get_customer(b.customer_id)
    unit = store.get_unit(b.unit_id)
    project = store.get_project(b.project_id)
    cur = b.currency
    return {
        "id": b.id,
        "booking_no": b.booking_no,
        "status": b.status,
        "currency": cur,
        "customer": {
            "id": customer.id if customer else None,
            "name": customer.name if customer else "",
            "cnic": customer.cnic if customer else "",
            "mobile": customer.mobile if customer else "",
            "address": customer.address if customer else "",
        },
        "unit": {
            "unit_no": unit.unit_no if unit else "",
            "category": unit.category if unit else "",
            "floor": unit.floor if unit else "",
            "size": unit.size if unit else 0,
            "size_unit": unit.size_unit if unit else "",
        },
        "project": {"name": project.name if project else "", "location": project.location if project else ""},
        "standard_price": Money(b.standard_minor, cur).format(),
        "discount": Money(b.discount_minor, cur).format(),
        "net_amount": Money(b.net_minor, cur).format(),
    }


def view(ctx: RequestContext, b: Booking) -> dict:
    schedule = _schedule_from_booking(b)
    totals = schedule.totals(date.today())
    return {
        **_header(ctx, b),
        "schedule": schedule.to_dict(),
        "totals": {
            "total_sale": totals.total_sale.format(),
            "total_received": totals.total_received.format(),
            "total_due_till_date": totals.total_due_till_date.format(),
            "total_balance": totals.total_balance.format(),
        },
        "payments": b.payments,
    }


def summary(ctx: RequestContext, b: Booking) -> dict:
    schedule = _schedule_from_booking(b)
    store = ctx.store
    customer = store.get_customer(b.customer_id)
    unit = store.get_unit(b.unit_id)
    return {
        "id": b.id,
        "booking_no": b.booking_no,
        "status": b.status,
        "customer": customer.name if customer else "",
        "unit": unit.unit_no if unit else "",
        "net_amount": Money(b.net_minor, b.currency).format(),
        "received": schedule.total_paid.format(),
        "outstanding": schedule.total_outstanding.format(),
        "currency": b.currency,
    }


# --------------------------------------------------------------------------
# Collection dashboard (aging)
# --------------------------------------------------------------------------
def overdue_dashboard(ctx: RequestContext) -> dict:
    store = ctx.require_tenant()
    today = date.today()
    buckets = {"0-30": 0, "31-60": 0, "61-90": 0, "90+": 0}
    rows = []
    currency = ctx.tenant.currency if ctx.tenant else "PKR"
    total_overdue = Money.zero(currency)
    for b in store.list_bookings():
        schedule = _schedule_from_booking(b)
        overdue_lines = schedule.overdue_lines(today)
        if not overdue_lines:
            continue
        booking_overdue = Money.zero(b.currency)
        max_days = 0
        for ln in overdue_lines:
            booking_overdue = booking_overdue + ln.outstanding
            days = (today - ln.due_date).days
            max_days = max(max_days, days)
            bucket = "0-30" if days <= 30 else "31-60" if days <= 60 else "61-90" if days <= 90 else "90+"
            buckets[bucket] += ln.outstanding.minor
        total_overdue = total_overdue + booking_overdue
        customer = store.get_customer(b.customer_id)
        rows.append(
            {
                "booking_id": b.id,
                "booking_no": b.booking_no,
                "customer": customer.name if customer else "",
                "overdue": booking_overdue.format(),
                "days_overdue": max_days,
            }
        )
    rows.sort(key=lambda r: r["days_overdue"], reverse=True)
    return {
        "currency": currency,
        "total_overdue": total_overdue.format(),
        "aging": {k: Money(v, currency).format() for k, v in buckets.items()},
        "rows": rows,
    }
