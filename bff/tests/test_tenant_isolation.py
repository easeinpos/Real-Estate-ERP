"""Acceptance criterion §12: strict tenant isolation.

Tenant A (gfs) must not be able to read Tenant B (skyline) data through ANY
endpoint. Note both tenants' first booking has the same opaque id ("BK-0001")
because ids are per-tenant — so resolving that id must return each tenant's own
record and never leak across the boundary.
"""

import unittest

from reps_bff.app import build_dispatcher

from .util import Client, logged_in


class TenantIsolationTest(unittest.TestCase):
    def setUp(self):
        # One shared backend so both tenants live in the same process.
        self.d = build_dispatcher()
        self.gfs = logged_in("gfs", "admin", self.d)
        self.sky = logged_in("skyline", "admin", self.d)

    def test_booking_ids_collide_but_do_not_leak(self):
        gfs_b = self.gfs.get("/api/bookings").body["bookings"]
        sky_b = self.sky.get("/api/bookings").body["bookings"]
        self.assertEqual([b["booking_no"] for b in gfs_b], ["test-0001"])
        self.assertEqual([b["booking_no"] for b in sky_b], ["SKY-0001"])
        # Same id string, different tenant -> different record.
        self.assertEqual(gfs_b[0]["id"], sky_b[0]["id"])  # both "BK-0001"
        gfs_view = self.gfs.get(f"/api/bookings/{gfs_b[0]['id']}").body
        sky_view = self.sky.get(f"/api/bookings/{sky_b[0]['id']}").body
        self.assertEqual(gfs_view["booking_no"], "test-0001")
        self.assertEqual(sky_view["booking_no"], "SKY-0001")
        self.assertEqual(gfs_view["currency"], "PKR")
        self.assertEqual(sky_view["currency"], "AED")

    def test_cannot_read_other_tenant_booking(self):
        # gfs uses the (shared) id but is scoped to gfs; it sees its OWN record,
        # never skyline's — and skyline's PKR/AED currency never appears.
        r = self.gfs.get("/api/bookings/BK-0001")
        self.assertEqual(r.status, 200)
        self.assertEqual(r.body["booking_no"], "test-0001")

    def test_cannot_read_nonexistent_in_own_scope(self):
        # An id that only exists in skyline's scope is 404 for gfs if not present.
        r = self.gfs.get("/api/bookings/BK-9999")
        self.assertEqual(r.status, 404)

    def test_lists_are_scoped(self):
        gfs_customers = self.gfs.get("/api/customers").body["customers"]
        sky_customers = self.sky.get("/api/customers").body["customers"]
        self.assertEqual([c["name"] for c in gfs_customers], ["Khalid Mehmood"])
        self.assertEqual([c["name"] for c in sky_customers], ["Aisha Al Mansoori"])
        gfs_units = {u["unit_no"] for u in self.gfs.get("/api/units").body["units"]}
        sky_units = {u["unit_no"] for u in self.sky.get("/api/units").body["units"]}
        self.assertIn("TEST-0001", gfs_units)
        self.assertNotIn("MH-1801", gfs_units)
        self.assertIn("MH-1801", sky_units)
        self.assertNotIn("TEST-0001", sky_units)

    def test_cannot_render_other_tenant_document(self):
        # Both ids are "BK-0001"; gfs renders ITS statement, with PKR + test-0001,
        # and skyline's data (AED, SKY-0001) is absent.
        html = self.gfs.get("/api/bookings/BK-0001/documents/statement").encode().decode()
        self.assertIn("test-0001", html)
        self.assertNotIn("SKY-0001", html)
        self.assertNotIn("AED", html)

    def test_payment_cannot_cross_tenants(self):
        # gfs admin posting to "BK-0001" only ever touches gfs's booking.
        before = self.sky.get("/api/bookings/BK-0001").body["totals"]["total_received"]
        self.gfs.post("/api/bookings/BK-0001/payments",
                      body={"amount": "1000", "received_on": "2025-03-01", "mode": "Cash"})
        after = self.sky.get("/api/bookings/BK-0001").body["totals"]["total_received"]
        self.assertEqual(before, after)  # skyline untouched

    def test_session_token_is_bound_to_its_tenant(self):
        # A gfs token can never be used to enumerate skyline; config returns gfs.
        cfg = self.gfs.get("/api/config").body
        self.assertEqual(cfg["tenant"]["id"], "gfs")
        self.assertEqual(cfg["tenant"]["currency"], "PKR")


if __name__ == "__main__":
    unittest.main()
