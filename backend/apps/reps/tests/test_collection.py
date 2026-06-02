import unittest
from datetime import date

from reps.core.collection import Payment, PaymentMode, apply_payment
from reps.core.money import Money
from reps.core.payment_schedule import LineStatus
from tests.test_payment_schedule import reference_plan
from reps.core.payment_schedule import generate_schedule


def pkr(x):
    return Money.of(x, "PKR")


class ApplyPaymentTest(unittest.TestCase):
    def setUp(self):
        self.schedule = generate_schedule(reference_plan())

    def _pay(self, amount, **kw):
        return apply_payment(
            self.schedule,
            Payment(amount=pkr(amount), received_on=date(2025, 2, 10),
                    mode=PaymentMode.CASH, **kw),
        )

    def test_full_booking_line(self):
        result = self._pay(20_000)
        booking = result.schedule.lines[0]
        self.assertEqual(booking.paid_amount, pkr(20_000))
        self.assertTrue(booking.outstanding.is_zero)
        self.assertEqual(result.unallocated_credit, pkr(0))
        self.assertEqual(len(result.allocations), 1)

    def test_partial_payment(self):
        result = self._pay(5_000)
        booking = result.schedule.lines[0]
        self.assertEqual(booking.paid_amount, pkr(5_000))
        self.assertEqual(booking.outstanding, pkr(15_000))
        self.assertEqual(booking.status(date(2025, 1, 1)), LineStatus.PARTIAL)

    def test_advance_spills_across_lines_oldest_first(self):
        result = self._pay(80_000)  # booking 20k + inst1 30k + inst2 30k
        self.assertEqual(
            [(a.sequence, a.amount.minor) for a in result.allocations],
            [(1, 2_000_000), (2, 3_000_000), (3, 3_000_000)],
        )
        self.assertTrue(result.unallocated_credit.is_zero)

    def test_overpayment_leaves_credit(self):
        result = self._pay(1_000_000)  # total due is 900,000
        self.assertEqual(result.schedule.total_outstanding, pkr(0))
        self.assertEqual(result.unallocated_credit, pkr(100_000))

    def test_targeted_allocation(self):
        # Force money onto installment 5 (sequence 6) regardless of age.
        result = self._pay(30_000, target_sequence=6)
        line = next(l for l in result.schedule.lines if l.sequence == 6)
        self.assertTrue(line.outstanding.is_zero)
        self.assertEqual(result.schedule.lines[0].outstanding, pkr(20_000))

    def test_records_reference_and_date(self):
        result = self._pay(20_000, reference="CHQ-001")
        self.assertEqual(result.schedule.lines[0].reference, "CHQ-001")
        self.assertEqual(result.schedule.lines[0].paid_date, date(2025, 2, 10))

    def test_does_not_mutate_input(self):
        self._pay(20_000)
        self.assertTrue(self.schedule.lines[0].paid_amount.is_zero)

    def test_currency_mismatch(self):
        with self.assertRaises(ValueError):
            apply_payment(
                self.schedule,
                Payment(amount=Money.of(1, "AED"), received_on=date(2025, 2, 10),
                        mode=PaymentMode.CASH),
            )

    def test_rejects_non_positive(self):
        with self.assertRaises(ValueError):
            self._pay(0)

    def test_sequential_payments_accumulate(self):
        first = self._pay(20_000)
        second = apply_payment(
            first.schedule,
            Payment(amount=pkr(30_000), received_on=date(2025, 2, 10), mode=PaymentMode.BANK),
        )
        self.assertEqual(second.schedule.total_paid, pkr(50_000))


if __name__ == "__main__":
    unittest.main()
