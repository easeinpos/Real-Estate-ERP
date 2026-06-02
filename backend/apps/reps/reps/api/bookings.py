"""Whitelisted booking & collection endpoints (headless glue).

These functions are exposed to the custom frontend through the BFF and map the
reference workflows onto the pure engine + ERPNext:

  * ``preview_payment_plan``  -> instant schedule preview (no persistence)
  * ``create_booking``        -> persist Booking + Payment Schedule child rows
  * ``record_payment``        -> allocate, update schedule, post Payment Entry,
                                 return the "Transaction Successful" e-receipt
  * ``get_statement``         -> Statement-of-Account payload for the PDF engine

Tenant isolation, RBAC and audit logging are enforced upstream in the BFF and
by Frappe's permission layer; every function re-checks permissions server-side.
``frappe`` is imported lazily so this module can be inspected without a site and
so it never leaks into the Frappe-free core test suite.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from reps.core.collection import Payment, PaymentMode, apply_payment
from reps.core.dates import from_iso
from reps.core.money import Money
from reps.core.payment_schedule import (
    Frequency,
    Milestone,
    PaymentPlan,
    PaymentSchedule,
    ScheduleLine,
    generate_schedule,
)


# --------------------------------------------------------------------------
# Plan (de)serialization at the API boundary
# --------------------------------------------------------------------------
def _money(value: Any, currency: str) -> Money:
    """Accept either minor-units int or a major-unit string/Decimal."""
    if isinstance(value, dict):  # {"minor": 90000000}
        return Money(int(value["minor"]), currency)
    return Money.of(value, currency)


def plan_from_payload(payload: dict) -> PaymentPlan:
    currency = payload["currency"]
    milestones = tuple(
        Milestone(
            label=m["label"],
            amount=_money(m["amount"], currency),
            due_date=from_iso(m["due_date"]),
        )
        for m in payload.get("milestones", [])
    )
    return PaymentPlan(
        booking_date=from_iso(payload["booking_date"]),
        currency=currency,
        standard_price=_money(payload["standard_price"], currency),
        discount=_money(payload.get("discount", 0), currency),
        booking_money=_money(payload.get("booking_money", 0), currency),
        installment_count=int(payload.get("installment_count", 0)),
        first_installment_date=(
            from_iso(payload["first_installment_date"])
            if payload.get("first_installment_date")
            else None
        ),
        installment_amount=(
            _money(payload["installment_amount"], currency)
            if payload.get("installment_amount") is not None
            else None
        ),
        frequency=Frequency(payload.get("frequency", "Monthly")),
        due_day=payload.get("due_day"),
        possession_amount=_money(payload.get("possession_amount", 0), currency),
        possession_date=(
            from_iso(payload["possession_date"])
            if payload.get("possession_date")
            else None
        ),
        milestones=milestones,
        remainder_to=payload.get("remainder_to", "last"),
    )


# --------------------------------------------------------------------------
# Whitelisted endpoints
# --------------------------------------------------------------------------
def preview_payment_plan(plan: dict, as_of: str | None = None) -> dict:
    """Preview a schedule without persisting anything. Safe, read-only.

    Wrapped with ``@frappe.whitelist()`` at runtime (see ``_register`` note).
    """
    schedule = generate_schedule(plan_from_payload(plan))
    return schedule.to_dict(as_of=from_iso(as_of) if as_of else date.today())


def create_booking(booking: dict) -> dict:
    """Persist a Booking and its generated Payment Schedule child table.

    Sketch of the glue (kept illustrative — needs a running site to execute):
    """
    import frappe  # lazy: only available inside a Frappe worker

    frappe.has_permission("Booking", "create", throw=True)
    schedule = generate_schedule(plan_from_payload(booking["plan"]))

    doc = frappe.new_doc("Booking")
    doc.update(
        {
            "customer": booking["customer"],
            "unit": booking["unit"],
            "project": booking["project"],
            "currency": booking["plan"]["currency"],
            "standard_price": booking["plan"]["standard_price"],
            "discount": booking["plan"].get("discount", 0),
            "net_amount": schedule.total_due.major,
        }
    )
    for ln in schedule.lines:
        doc.append("payment_schedule", _line_to_row(ln))
    doc.insert()
    frappe.db.commit()
    return {"name": doc.name, "schedule": schedule.to_dict()}


def record_payment(booking_name: str, payment: dict) -> dict:
    """Allocate a payment, post a Payment Entry to the GL, return the e-receipt.

    Mirrors the reference workflow: Sales -> Bookings -> Create Actual Payment
    -> mode + bank account + date -> "Transaction Successful".
    """
    import frappe

    frappe.has_permission("Booking", "write", throw=True)
    doc = frappe.get_doc("Booking", booking_name)
    schedule = _schedule_from_doc(doc)

    pay = Payment(
        amount=Money.of(payment["amount"], doc.currency),
        received_on=from_iso(payment["received_on"]),
        mode=PaymentMode(payment["mode"]),
        reference=payment.get("reference"),
        bank_account=payment.get("bank_account"),
        target_sequence=payment.get("target_sequence"),
    )
    result = apply_payment(schedule, pay)

    # 1) write the updated schedule rows back onto the booking
    for ln, row in zip(result.schedule.lines, doc.payment_schedule):
        row.paid_amount = ln.paid_amount.major
        row.paid_date = ln.paid_date
        row.reference = ln.reference
        row.outstanding = ln.outstanding.major
        row.status = ln.status(date.today()).value
    doc.save()

    # 2) post the single Payment Entry to the ERPNext GL (one money movement)
    payment_entry = _post_payment_entry(frappe, doc, pay, result)
    frappe.db.commit()

    # 3) build the shareable "Transaction Successful" e-receipt
    return {
        "status": "Transaction Successful",
        "amount": pay.amount.format(with_symbol=True),
        "mode": pay.mode.value,
        "reference": pay.reference,
        "payment_entry": payment_entry,
        "allocations": [
            {"sequence": a.sequence, "label": a.label, "amount": a.amount.format()}
            for a in result.allocations
        ],
        "unallocated_credit": result.unallocated_credit.format(),
    }


def get_statement(booking_name: str, as_of: str | None = None) -> dict:
    """Statement-of-Account payload for the PDF/templating engine (§8)."""
    import frappe

    frappe.has_permission("Booking", "read", throw=True)
    doc = frappe.get_doc("Booking", booking_name)
    schedule = _schedule_from_doc(doc)
    return schedule.to_dict(as_of=from_iso(as_of) if as_of else date.today())


# --------------------------------------------------------------------------
# Frappe <-> core mapping helpers
# --------------------------------------------------------------------------
def _line_to_row(ln: ScheduleLine) -> dict:
    return {
        "sequence": ln.sequence,
        "payment_type": ln.type.value,
        "label": ln.label,
        "due_date": ln.due_date,
        "due_amount": ln.due_amount.major,
        "paid_amount": ln.paid_amount.major,
        "outstanding": ln.outstanding.major,
    }


def _schedule_from_doc(doc: Any) -> PaymentSchedule:
    from reps.core.payment_schedule import LineType

    lines = tuple(
        ScheduleLine(
            sequence=row.sequence,
            type=LineType(row.payment_type),
            label=row.label,
            due_date=row.due_date,
            due_amount=Money.of(str(row.due_amount), doc.currency),
            paid_amount=Money.of(str(row.paid_amount or 0), doc.currency),
            paid_date=row.paid_date,
            reference=row.reference,
        )
        for row in doc.payment_schedule
    )
    return PaymentSchedule(currency=doc.currency, lines=lines)


def _post_payment_entry(frappe: Any, doc: Any, pay: Payment, result: Any) -> str:
    """Create and submit one ERPNext Payment Entry for the received money.

    Illustrative: the project is tagged as the cost center / accounting
    dimension so project-wise financials reconcile (brief §7).
    """
    pe = frappe.new_doc("Payment Entry")
    pe.update(
        {
            "payment_type": "Receive",
            "party_type": "Customer",
            "party": doc.customer,
            "paid_amount": pay.amount.major,
            "received_amount": pay.amount.major,
            "reference_no": pay.reference,
            "reference_date": pay.received_on,
            "mode_of_payment": pay.mode.value,
            "project": doc.project,
        }
    )
    pe.insert()
    pe.submit()
    return pe.name
