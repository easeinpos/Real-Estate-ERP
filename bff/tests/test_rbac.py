import unittest

from reps_bff import rbac

from .util import logged_in


class PermissionMatrixTest(unittest.TestCase):
    def test_super_admin_wildcard(self):
        self.assertTrue(rbac.has_permission([rbac.SUPER_ADMIN], "anything:at:all"))

    def test_sales_officer_scope(self):
        self.assertTrue(rbac.has_permission([rbac.SALES_OFFICER], "booking:create"))
        self.assertFalse(rbac.has_permission([rbac.SALES_OFFICER], "payment:record"))

    def test_customer_is_portal_only(self):
        self.assertTrue(rbac.has_permission([rbac.CUSTOMER], "portal:self"))
        self.assertFalse(rbac.has_permission([rbac.CUSTOMER], "booking:read"))


class EnforcementTest(unittest.TestCase):
    def test_sales_officer_cannot_record_payment(self):
        c = logged_in("gfs", "sara")
        r = c.post("/api/bookings/BK-0001/payments",
                   body={"amount": "1", "received_on": "2025-03-01", "mode": "Cash"})
        self.assertEqual(r.status, 403)

    def test_accounts_officer_cannot_create_booking(self):
        c = logged_in("gfs", "ali")
        r = c.post("/api/bookings", body={"customer_id": "x", "project_id": "y",
                                          "unit_id": "z", "plan": {}})
        self.assertEqual(r.status, 403)

    def test_customer_blocked_from_booking_list_but_can_use_portal(self):
        c = logged_in("gfs", "khalid")
        self.assertEqual(c.get("/api/bookings").status, 403)
        portal = c.get("/api/portal/bookings")
        self.assertEqual(portal.status, 200)
        self.assertEqual([b["booking_no"] for b in portal.body["bookings"]], ["test-0001"])

    def test_tenant_user_blocked_from_platform_endpoints(self):
        c = logged_in("gfs", "admin")
        self.assertEqual(c.get("/api/admin/tenants").status, 403)

    def test_collection_officer_sees_overdue(self):
        c = logged_in("gfs", "kamran")
        r = c.get("/api/collection/overdue")
        self.assertEqual(r.status, 200)
        self.assertTrue(len(r.body["rows"]) >= 1)


if __name__ == "__main__":
    unittest.main()
