from frappe.model.document import Document


class PaymentScheduleItem(Document):
    """Child row of a Booking's payment schedule.

    Authoritative values are produced by ``reps.core.payment_schedule`` and
    written here by ``reps.api.bookings``; this controller only carries the
    persisted row. Keep business logic in ``reps.core``.
    """

    pass
