import unittest
from decimal import Decimal

from reps.core.money import CurrencyMismatchError, Money, total


class MoneyConstructionTest(unittest.TestCase):
    def test_of_uses_minor_units(self):
        self.assertEqual(Money.of(900000, "PKR").minor, 90000000)
        self.assertEqual(Money.of("1234.56", "AED").minor, 123456)
        self.assertEqual(Money.of(Decimal("0.01"), "PKR").minor, 1)

    def test_zero(self):
        self.assertTrue(Money.zero("PKR").is_zero)

    def test_rejects_float_to_avoid_rounding_error(self):
        with self.assertRaises(TypeError):
            Money.of(1234.56, "PKR")

    def test_rejects_unknown_currency(self):
        with self.assertRaises(ValueError):
            Money.of(10, "USD")

    def test_major_is_exact_decimal(self):
        self.assertEqual(Money.of("900000", "PKR").major, Decimal("900000.00"))


class MoneyArithmeticTest(unittest.TestCase):
    def test_add_and_sub(self):
        a = Money.of(1000, "PKR")
        b = Money.of(250, "PKR")
        self.assertEqual((a + b).minor, Money.of(1250, "PKR").minor)
        self.assertEqual((a - b).minor, Money.of(750, "PKR").minor)

    def test_times(self):
        self.assertEqual(Money.of(30000, "PKR").times(29), Money.of(870000, "PKR"))

    def test_currency_mismatch_raises(self):
        with self.assertRaises(CurrencyMismatchError):
            Money.of(1, "PKR") + Money.of(1, "AED")

    def test_comparisons(self):
        self.assertTrue(Money.of(5, "AED") > Money.of(4, "AED"))
        self.assertTrue(Money.of(4, "AED") <= Money.of(4, "AED"))

    def test_total_of_empty_is_zero(self):
        self.assertTrue(total([], "PKR").is_zero)


class MoneyAllocateTest(unittest.TestCase):
    def test_even_split_is_exact(self):
        parts = Money.of(870000, "PKR").allocate(29)
        self.assertEqual(len(parts), 29)
        self.assertTrue(all(p == Money.of(30000, "PKR") for p in parts))
        self.assertEqual(sum(p.minor for p in parts), 87000000)

    def test_uneven_split_loses_nothing(self):
        # 100.00 / 3 -> 33.34 + 33.33 + 33.33 = 100.00 exactly
        parts = Money.of(100, "PKR").allocate(3)
        self.assertEqual(sum(p.minor for p in parts), 10000)
        self.assertEqual({p.minor for p in parts}, {3334, 3333})

    def test_weighted_split(self):
        parts = Money.of(100, "AED").allocate([1, 1, 2])
        self.assertEqual([p.minor for p in parts], [2500, 2500, 5000])
        self.assertEqual(sum(p.minor for p in parts), 10000)

    def test_rejects_bad_parts(self):
        with self.assertRaises(ValueError):
            Money.of(10, "PKR").allocate(0)


class MoneyFormatTest(unittest.TestCase):
    def test_grouping_matches_reference_docs(self):
        self.assertEqual(Money.of(1000000, "PKR").format(), "1,000,000.00")
        self.assertEqual(Money.of("900000", "PKR").format(), "900,000.00")

    def test_with_symbol(self):
        self.assertEqual(Money.of(500, "AED").format(with_symbol=True), "AED 500.00")

    def test_negative(self):
        self.assertEqual(Money.of(-100000, "PKR").format(), "-100,000.00")

    def test_locale_separator_override(self):
        # Demonstrates locale-overridable separators for ur/ar rendering.
        self.assertEqual(
            Money.of(1000000, "PKR").format(thousands=" ", decimal_point=","),
            "1 000 000,00",
        )


if __name__ == "__main__":
    unittest.main()
