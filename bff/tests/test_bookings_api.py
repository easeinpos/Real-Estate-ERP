import unittest

from .util import logged_in

PLAN = {
    "booking_date": "2025-01-15", "currency": "PKR", "standard_price": "1000000",
    "discount": "100000", "booking_money": "20000", "installment_count": 29,
    "first_installment_date": "2025-02-10", "due_day": 10,
    "possession_amount": "10000", "possession_date": "2028-09-10",
}


class PreviewTest(unittest.TestCase):
    def test_preview_reconciles(self):
        c = logged_in("gfs", "sara")
        r = c.post("/api/payment-plans/preview", body={"plan": PLAN})
        self.assertEqual(r.status, 200)
        self.assertEqual(len(r.body["lines"]), 31)
        self.assertEqual(r.body["totals"]["total_sale"], "900,000.00")

    def test_preview_rejects_non_reconciling_plan(self):
        c = logged_in("gfs", "sara")
        bad = {**PLAN, "installment_amount": "31000"}
        r = c.post("/api/payment-plans/preview", body={"plan": bad})
        self.assertEqual(r.status, 422)  # ReconciliationError


class BookingLifecycleTest(unittest.TestCase):
    def setUp(self):
        self.c = logged_in("gfs", "sara")
        self.customer = self.c.get("/api/customers").body["customers"][0]
        self.project = self.c.get("/api/projects").body["projects"][0]
        self.unit = next(u for u in self.c.get("/api/units").body["units"]
                         if u["status"] == "Available")

    def _create(self):
        return self.c.post("/api/bookings", body={
            "customer_id": self.customer["id"], "project_id": self.project["id"],
            "unit_id": self.unit["id"], "plan": PLAN,
        })

    def test_create_marks_unit_booked(self):
        r = self._create()
        self.assertEqual(r.status, 201)
        self.assertEqual(r.body["net_amount"], "900,000.00")
        unit = next(u for u in self.c.get("/api/units").body["units"]
                    if u["id"] == self.unit["id"])
        self.assertEqual(unit["status"], "Booked")

    def test_cannot_double_book_a_unit(self):
        self._create()
        self.assertEqual(self._create().status, 409)

    def test_record_payment_updates_outstanding(self):
        bid = self._create().body["id"]
        accounts = logged_in("gfs", "ali", self.c.d)  # share the same backend
        pay = accounts.post(f"/api/bookings/{bid}/payments", body={
            "amount": "50000", "received_on": "2025-02-10", "mode": "Cash", "reference": "R1",
        })
        self.assertEqual(pay.status, 200)
        self.assertEqual(pay.body["status"], "Transaction Successful")
        self.assertEqual(pay.body["payment_entry"][:3], "PE-")
        view = accounts.get(f"/api/bookings/{bid}").body
        self.assertEqual(view["totals"]["total_received"], "50,000.00")
        self.assertEqual(view["totals"]["total_balance"], "850,000.00")

    def test_statement_endpoint(self):
        bid = self._create().body["id"]
        r = self.c.get(f"/api/bookings/{bid}/statement")
        self.assertEqual(r.status, 200)
        self.assertEqual(r.body["schedule"]["totals"]["total_sale"], "900,000.00")


class NoticesAndCollectionTest(unittest.TestCase):
    def test_seeded_booking_is_overdue(self):
        # The seeded test-0001 starts in 2025 -> overdue as of today.
        c = logged_in("gfs", "imran")
        r = c.get("/api/bookings/BK-0001/notices")
        self.assertEqual(r.status, 200)
        self.assertTrue(r.body["due"])
        self.assertIn(r.body["level"], ("DEMAND", "REMINDER", "FINAL"))

    def test_collection_dashboard_has_aging(self):
        c = logged_in("gfs", "kamran")
        r = c.get("/api/collection/overdue").body
        self.assertIn("aging", r)
        self.assertTrue(any(row["booking_no"] == "test-0001" for row in r["rows"]))


if __name__ == "__main__":
    unittest.main()
