"""Map a document type + booking to rendered HTML."""

from __future__ import annotations

from ..context import RequestContext
from ..errors import BadRequest, NotFound
from ..services import bookings as booking_svc
from . import templates

DOCUMENT_TYPES = (
    "payment-schedule",
    "booking-form-office",
    "booking-form-client",
    "statement",
    "receipt",
)


def render_document(ctx: RequestContext, booking_id: str, doctype: str, lang: str | None) -> str:
    if doctype not in DOCUMENT_TYPES:
        raise BadRequest(f"Unknown document type: {doctype}")
    store = ctx.require_tenant()
    booking = store.get_booking(booking_id)
    if booking is None:
        raise NotFound("Booking not found")
    ctx.require_own_customer(booking.customer_id)

    tenant = ctx.tenant
    lang = lang or (tenant.default_locale if tenant else "en")
    header = booking_svc._header(ctx, booking)
    sched = booking_svc.schedule_for(booking).to_dict()

    if doctype == "payment-schedule":
        return templates.payment_schedule(tenant, header, sched, lang)
    if doctype == "statement":
        return templates.statement(tenant, header, sched, lang)
    if doctype == "booking-form-office":
        return templates.booking_form(tenant, header, sched, lang, copy="OFFICE")
    if doctype == "booking-form-client":
        return templates.booking_form(tenant, header, sched, lang, copy="CLIENT")
    if doctype == "receipt":
        last_payment = booking.payments[-1] if booking.payments else None
        return templates.receipt(tenant, header, last_payment, lang)
    raise BadRequest(f"Unhandled document type: {doctype}")  # pragma: no cover
