import unittest
from datetime import date

from reps.core.money import Money
from reps.core.payment_schedule import (
    Frequency,
    LineStatus,
    LineType,
    Milestone,
    PaymentPlan,
    ReconciliationError,
    ScheduleLine,
    generate_schedule,
    reschedule,
)


def pkr(x):
    return Money.of(x, "PKR")


def reference_plan(installment_amount=None):
    """The reference booking test-0001: 1000 sqft commercial, net 900,000."""
    return PaymentPlan(
        booking_date=date(2025, 1, 15),
        currency="PKR",
        standard_price=pkr(1_000_000),
        discount=pkr(100_000),
        booking_money=pkr(20_000),
        installment_count=29,
        first_installment_date=date(2025, 2, 10),
        installment_amount=installment_amount,
        frequency=Frequency.MONTHLY,
        due_day=10,
        possession_amount=pkr(10_000),
        possession_date=date(2028, 9, 10),
    )


class ReferenceSampleTest(unittest.TestCase):
    """Must match the attached sample exactly and reconcile financially."""

    def test_net_amount(self):
        self.assertEqual(reference_plan().net_amount, pkr(900_000))

    def test_derived_installment_is_30000(self):
        schedule = generate_schedule(reference_plan())
        installments = [l for l in schedule.lines if l.type == LineType.INSTALLMENT]
        self.assertEqual(len(installments), 29)
        self.assertTrue(all(l.due_amount == pkr(30_000) for l in installments))

    def test_line_composition_and_order(self):
        schedule = generate_schedule(reference_plan())
        self.assertEqual(len(schedule.lines), 31)  # booking + 29 + possession
        self.assertEqual(schedule.lines[0].type, LineType.BOOKING)
        self.assertEqual(schedule.lines[0].due_amount, pkr(20_000))
        self.assertEqual(schedule.lines[-1].type, LineType.POSSESSION)
        self.assertEqual(schedule.lines[-1].due_amount, pkr(10_000))
        self.assertEqual(schedule.lines[-1].due_date, date(2028, 9, 10))
        # Sequences are 1..31 and due dates are non-decreasing.
        self.assertEqual([l.sequence for l in schedule.lines], list(range(1, 32)))
        dues = [l.due_date for l in schedule.lines]
        self.assertEqual(dues, sorted(dues))

    def test_schedule_reconciles_to_net(self):
        schedule = generate_schedule(reference_plan())
        self.assertEqual(schedule.total_due, pkr(900_000))

    def test_explicit_amount_matches_derived(self):
        explicit = generate_schedule(reference_plan(installment_amount=pkr(30_000)))
        self.assertEqual(explicit.total_due, pkr(900_000))


class ReconciliationGuardTest(unittest.TestCase):
    def test_explicit_amount_that_does_not_reconcile_raises(self):
        with self.assertRaises(ReconciliationError):
            generate_schedule(reference_plan(installment_amount=pkr(31_000)))

    def test_discount_cannot_exceed_price(self):
        with self.assertRaises(ValueError):
            PaymentPlan(
                booking_date=date(2025, 1, 1),
                currency="PKR",
                standard_price=pkr(100),
                discount=pkr(200),
            )

    def test_fixed_components_exceeding_net_raise(self):
        plan = PaymentPlan(
            booking_date=date(2025, 1, 1),
            currency="PKR",
            standard_price=pkr(100_000),
            booking_money=pkr(90_000),
            installment_count=2,
            first_installment_date=date(2025, 2, 1),
            possession_amount=pkr(50_000),
            possession_date=date(2026, 1, 1),
        )
        with self.assertRaises(ReconciliationError):
            generate_schedule(plan)


class RemainderDistributionTest(unittest.TestCase):
    def test_uneven_division_still_reconciles(self):
        # net 100,000, 3 installments -> 33,333.34 + 33,333.33 + 33,333.33
        plan = PaymentPlan(
            booking_date=date(2025, 1, 1),
            currency="PKR",
            standard_price=pkr(100_000),
            installment_count=3,
            first_installment_date=date(2025, 2, 1),
        )
        schedule = generate_schedule(plan)
        self.assertEqual(schedule.total_due, pkr(100_000))
        minors = sorted(l.due_amount.minor for l in schedule.lines)
        self.assertEqual(minors, [3333333, 3333333, 3333334])

    def test_remainder_to_last(self):
        plan = PaymentPlan(
            booking_date=date(2025, 1, 1),
            currency="PKR",
            standard_price=pkr(100_000),
            installment_count=3,
            first_installment_date=date(2025, 2, 1),
            remainder_to="last",
        )
        schedule = generate_schedule(plan)
        # The odd extra paisa lands on the final installment.
        self.assertEqual(schedule.lines[-1].due_amount.minor, 3333334)


class StatusTest(unittest.TestCase):
    def setUp(self):
        self.schedule = generate_schedule(reference_plan())

    def test_pending_before_due(self):
        line = self.schedule.lines[1]  # first installment, due 2025-02-10
        self.assertEqual(line.status(date(2025, 1, 20)), LineStatus.PENDING)

    def test_overdue_after_due(self):
        line = self.schedule.lines[1]
        self.assertEqual(line.status(date(2025, 3, 1)), LineStatus.OVERDUE)

    def test_paid_and_partial(self):
        ln = self.schedule.lines[1]
        paid = ScheduleLine(
            sequence=ln.sequence,
            type=ln.type,
            label=ln.label,
            due_date=ln.due_date,
            due_amount=ln.due_amount,
            paid_amount=pkr(30_000),
        )
        self.assertEqual(paid.status(date(2025, 3, 1)), LineStatus.PAID)
        partial = ScheduleLine(
            sequence=ln.sequence,
            type=ln.type,
            label=ln.label,
            due_date=ln.due_date,
            due_amount=ln.due_amount,
            paid_amount=pkr(10_000),
        )
        # Partial before the due date is "Partial", after it is "Overdue".
        self.assertEqual(partial.status(date(2025, 2, 1)), LineStatus.PARTIAL)
        self.assertEqual(partial.status(date(2025, 3, 1)), LineStatus.OVERDUE)


class StatementTotalsTest(unittest.TestCase):
    def test_totals_match_statement_of_account(self):
        schedule = generate_schedule(reference_plan())
        # As of just after the booking date: only the booking line is due.
        totals = schedule.totals(date(2025, 1, 20))
        self.assertEqual(totals.total_sale, pkr(900_000))
        self.assertEqual(totals.total_received, pkr(0))
        self.assertEqual(totals.total_due_till_date, pkr(20_000))
        self.assertEqual(totals.total_balance, pkr(900_000))

    def test_due_till_date_accumulates(self):
        schedule = generate_schedule(reference_plan())
        # After two installments are due (booking + Feb + Mar).
        totals = schedule.totals(date(2025, 3, 15))
        self.assertEqual(totals.total_due_till_date, pkr(80_000))  # 20k + 30k + 30k


class RescheduleTest(unittest.TestCase):
    def test_carries_paid_forward(self):
        original = generate_schedule(reference_plan())
        # Pretend 50,000 has been paid (booking 20k + first installment 30k).
        from reps.core.collection import Payment, PaymentMode, apply_payment

        result = apply_payment(
            original,
            Payment(amount=pkr(50_000), received_on=date(2025, 2, 10), mode=PaymentMode.CASH),
        )
        self.assertEqual(result.schedule.total_paid, pkr(50_000))

        # Reschedule onto a different structure; paid amount must be preserved.
        new_plan = reference_plan(installment_amount=pkr(30_000))
        rescheduled = reschedule(result.schedule, new_plan)
        self.assertEqual(rescheduled.total_paid, pkr(50_000))
        self.assertEqual(rescheduled.total_due, pkr(900_000))


class SerializationTest(unittest.TestCase):
    def test_to_dict_shape(self):
        schedule = generate_schedule(reference_plan())
        data = schedule.to_dict(as_of=date(2025, 1, 20))
        self.assertEqual(data["currency"], "PKR")
        self.assertEqual(len(data["lines"]), 31)
        first = data["lines"][0]
        self.assertEqual(first["type"], "Booking")
        self.assertEqual(first["due_amount"], "20,000.00")
        self.assertEqual(first["due_date_human"], "15-Jan-2025")
        self.assertEqual(data["totals"]["total_sale"], "900,000.00")


if __name__ == "__main__":
    unittest.main()
