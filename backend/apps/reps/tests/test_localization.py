import unittest

from reps.core import localization as loc


class CnicTest(unittest.TestCase):
    def test_valid_and_format(self):
        self.assertTrue(loc.is_valid_cnic("42101-1234567-8"))
        self.assertTrue(loc.is_valid_cnic("4210112345678"))
        self.assertEqual(loc.format_cnic("4210112345678"), "42101-1234567-8")

    def test_invalid_length(self):
        self.assertFalse(loc.is_valid_cnic("12345-678"))

    def test_invalid_leading_zero_region(self):
        self.assertFalse(loc.is_valid_cnic("02101-1234567-8"))

    def test_format_requires_13_digits(self):
        with self.assertRaises(ValueError):
            loc.format_cnic("123")


class EmiratesIdTest(unittest.TestCase):
    def test_valid_with_luhn(self):
        # 784-1985-1234567-? -> compute the check digit that makes Luhn pass.
        base = "78419851234567"
        check = self._luhn_check_digit(base)
        full = base + str(check)
        self.assertTrue(loc.is_valid_emirates_id(full))
        self.assertEqual(loc.format_emirates_id(full), f"784-1985-1234567-{check}")

    def test_rejects_bad_prefix(self):
        self.assertFalse(loc.is_valid_emirates_id("123456789012345"))

    def test_rejects_bad_luhn(self):
        base = "78419851234567"
        bad = base + str((self._luhn_check_digit(base) + 1) % 10)
        self.assertFalse(loc.is_valid_emirates_id(bad))

    @staticmethod
    def _luhn_check_digit(digits: str) -> int:
        total = 0
        for i, ch in enumerate(reversed(digits)):
            d = int(ch)
            if i % 2 == 0:  # position that will be doubled once check digit appended
                d *= 2
                if d > 9:
                    d -= 9
            total += d
        return (10 - total % 10) % 10


class TrnTest(unittest.TestCase):
    def test_valid(self):
        self.assertTrue(loc.is_valid_trn("100123456700003"))

    def test_invalid(self):
        self.assertFalse(loc.is_valid_trn("12345"))


class MsisdnTest(unittest.TestCase):
    def test_pakistan_local(self):
        self.assertEqual(loc.normalize_msisdn("0301-2345678", "PK"), "+923012345678")

    def test_uae_local(self):
        self.assertEqual(loc.normalize_msisdn("050 123 4567", "AE"), "+971501234567")

    def test_already_e164(self):
        self.assertEqual(loc.normalize_msisdn("+923012345678", "PK"), "+923012345678")

    def test_double_zero_prefix(self):
        self.assertEqual(loc.normalize_msisdn("00923012345678", "PK"), "+923012345678")

    def test_unknown_country(self):
        with self.assertRaises(ValueError):
            loc.normalize_msisdn("123", "ZZ")


class RtlTest(unittest.TestCase):
    def test_rtl_locales(self):
        self.assertTrue(loc.is_rtl("ur"))
        self.assertTrue(loc.is_rtl("ar"))
        self.assertFalse(loc.is_rtl("en"))


if __name__ == "__main__":
    unittest.main()
