import unittest

from reps_bff.documents import DOCUMENT_TYPES

from .util import logged_in


class DocumentRenderTest(unittest.TestCase):
    def setUp(self):
        self.c = logged_in("gfs", "ali")  # accounts officer has document:read

    def _html(self, doctype, **q):
        r = self.c.get(f"/api/bookings/BK-0001/documents/{doctype}", query=q)
        self.assertEqual(r.status, 200, f"{doctype}: {r.body}")
        self.assertIn("text/html", r.content_type)
        return r.encode().decode()

    def test_all_document_types_render(self):
        for doctype in DOCUMENT_TYPES:
            html = self._html(doctype)
            self.assertIn("<html", html)
            self.assertIn("DEALS ABAAD", html)  # tenant branding lockup

    def test_statement_has_ledger_and_totals(self):
        html = self._html("statement")
        self.assertIn("Total Balance", html)
        self.assertIn("Outstanding", html)
        self.assertIn("PK36MEZN0001230112345678", html)  # bank IBAN

    def test_payment_schedule_reconciles_visually(self):
        html = self._html("payment-schedule")
        self.assertIn("900,000.00", html)  # net amount
        self.assertIn("Possession", html)

    def test_booking_form_has_terms(self):
        html = self._html("booking-form-office")
        self.assertIn("OFFICE COPY", html)
        self.assertIn("non-refundable", html)
        self.assertIn("5% transfer fee", html)

    def test_rtl_for_urdu(self):
        html = self._html("statement", lang="ur")
        self.assertIn('dir="rtl"', html)

    def test_unknown_document_type(self):
        r = self.c.get("/api/bookings/BK-0001/documents/nope")
        self.assertEqual(r.status, 400)


if __name__ == "__main__":
    unittest.main()
