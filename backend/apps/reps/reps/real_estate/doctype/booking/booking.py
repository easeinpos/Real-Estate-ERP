import frappe
from frappe.model.document import Document

from reps.core.money import Money


class Booking(Document):
    """Booking controller.

    Validation that touches money flows through ``reps.core`` so the persisted
    ``net_amount`` always equals ``standard_price - discount`` and matches the
    generated schedule. Schedule generation itself is driven by
    ``reps.api.bookings`` (which calls ``reps.core.payment_schedule``).
    """

    def validate(self):
        currency = self.currency or "PKR"
        standard = Money.of(str(self.standard_price or 0), currency)
        discount = Money.of(str(self.discount or 0), currency)
        if discount > standard:
            frappe.throw("Discount cannot exceed the standard price")
        net = standard - discount
        self.net_amount = net.major

        if self.payment_schedule:
            scheduled = Money.zero(currency)
            for row in self.payment_schedule:
                scheduled = scheduled + Money.of(str(row.due_amount or 0), currency)
            if scheduled != net:
                frappe.throw(
                    f"Payment schedule total {scheduled.format()} does not "
                    f"reconcile to the net amount {net.format()}"
                )
