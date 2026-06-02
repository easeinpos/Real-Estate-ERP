import unittest
from datetime import date, timedelta

from reps.core.money import Money
from reps.core.notices import (
    NoticeConfig,
    NoticeLevel,
    NoticeOutcome,
    evaluate,
)
from reps.core.payment_schedule import PaymentPlan, generate_schedule
from tests.test_payment_schedule import reference_plan


def pkr(x):
    return Money.of(x, "PKR")


def single_line_schedule(due):
    """A one-installment schedule so the ladder can be tested in isolation."""
    plan = PaymentPlan(
        booking_date=due,
        currency="PKR",
        standard_price=pkr(30_000),
        installment_count=1,
        first_installment_date=due,
    )
    return generate_schedule(plan)


class NoticeConfigTest(unittest.TestCase):
    def test_thresholds_must_increase(self):
        with self.assertRaises(ValueError):
            NoticeConfig(demand_after_days=30, reminder_after_days=15)

    def test_level_for(self):
        cfg = NoticeConfig()
        self.assertIsNone(cfg.level_for(10))
        self.assertEqual(cfg.level_for(15), NoticeLevel.DEMAND)
        self.assertEqual(cfg.level_for(30), NoticeLevel.REMINDER)
        self.assertEqual(cfg.level_for(45), NoticeLevel.FINAL)


class LadderTest(unittest.TestCase):
    """Single overdue line crossing the 15/30/45/60-day thresholds."""

    def setUp(self):
        self.due = date(2025, 2, 10)
        self.schedule = single_line_schedule(self.due)

    def test_no_notice_before_due(self):
        self.assertIsNone(evaluate(self.schedule, self.due - timedelta(days=1)))

    def test_no_notice_within_grace(self):
        self.assertIsNone(evaluate(self.schedule, self.due + timedelta(days=14)))

    def test_demand_at_15_days(self):
        rec = evaluate(self.schedule, self.due + timedelta(days=15))
        self.assertEqual(rec.outcome, NoticeOutcome.NOTICE)
        self.assertEqual(rec.level, NoticeLevel.DEMAND)
        self.assertEqual(rec.outstanding, pkr(30_000))

    def test_reminder_at_30_days(self):
        rec = evaluate(self.schedule, self.due + timedelta(days=30))
        self.assertEqual(rec.level, NoticeLevel.REMINDER)

    def test_final_at_45_days(self):
        rec = evaluate(self.schedule, self.due + timedelta(days=45))
        self.assertEqual(rec.level, NoticeLevel.FINAL)

    def test_cancellation_eligible_at_60_days(self):
        rec = evaluate(self.schedule, self.due + timedelta(days=60))
        self.assertEqual(rec.outcome, NoticeOutcome.CANCELLATION_ELIGIBLE)
        self.assertEqual(rec.level, NoticeLevel.FINAL)


class EvaluateMultiLineTest(unittest.TestCase):
    """Across a full schedule, escalation follows the most-overdue line and the
    outstanding breakdown covers every overdue line (brief §6)."""

    def setUp(self):
        self.schedule = generate_schedule(reference_plan())

    def test_no_notice_when_nothing_overdue(self):
        self.assertIsNone(evaluate(self.schedule, date(2025, 1, 1)))

    def test_outstanding_breakdown_covers_all_overdue_lines(self):
        # As of 2025-05-01: booking + Feb/Mar/Apr installments are overdue.
        rec = evaluate(self.schedule, date(2025, 5, 1))
        self.assertEqual(rec.outstanding, pkr(110_000))  # 20k + 3 x 30k
        self.assertEqual(rec.overdue_sequences, (1, 2, 3, 4))

    def test_escalates_on_most_overdue_line(self):
        # Booking due 2025-01-15; by 2025-03-05 it is ~49 days overdue -> FINAL.
        rec = evaluate(self.schedule, date(2025, 3, 5))
        self.assertEqual(rec.level, NoticeLevel.FINAL)


if __name__ == "__main__":
    unittest.main()
