import unittest

from reps_bff.app import build_dispatcher

from .util import Client, logged_in


class PlatformAdminTest(unittest.TestCase):
    def setUp(self):
        self.d = build_dispatcher()
        self.owner = logged_in("$platform", "owner", self.d)

    def test_lists_tenants_and_plans(self):
        tenants = self.owner.get("/api/admin/tenants").body["tenants"]
        self.assertEqual({t["id"] for t in tenants}, {"gfs", "skyline"})
        plans = self.owner.get("/api/admin/plans").body["plans"]
        self.assertEqual(len(plans), 3)

    def test_usage_metrics(self):
        usage = {u["tenant_id"]: u for u in self.owner.get("/api/admin/usage").body["usage"]}
        self.assertEqual(usage["gfs"]["bookings"], 1)
        self.assertEqual(usage["gfs"]["units"], 4)
        self.assertGreaterEqual(usage["gfs"]["users"], 6)

    def test_generate_invoices_is_idempotent(self):
        first = self.owner.post("/api/admin/billing/invoices/generate",
                                body={"period": "2026-06"}).body["invoices"]
        self.assertEqual(len(first), 2)  # one per active tenant
        again = self.owner.post("/api/admin/billing/invoices/generate",
                                body={"period": "2026-06"}).body["invoices"]
        self.assertEqual(len(again), 2)  # not duplicated

    def test_provision_then_login(self):
        r = self.owner.post("/api/admin/tenants", body={
            "id": "acme", "name": "Acme Estates", "country": "PK",
            "verticals": ["builders"], "plan_id": "starter",
            "admin_username": "boss", "admin_password": "demo1234",
        })
        self.assertEqual(r.status, 201)
        # The new tenant's admin can log into the isolated workspace.
        c = Client(self.d)
        self.assertEqual(c.login("acme", "boss").status, 200)

    def test_suspend_blocks_tenant_mid_session(self):
        gfs = logged_in("gfs", "admin", self.d)
        self.assertEqual(gfs.get("/api/config").status, 200)
        self.owner.post("/api/admin/tenants/gfs/status", body={"status": "suspended"})
        # existing session is now rejected
        self.assertEqual(gfs.get("/api/config").status, 403)
        # and new logins are refused
        self.assertEqual(Client(self.d).login("gfs", "admin").status, 401)

    def test_provision_requires_valid_plan(self):
        r = self.owner.post("/api/admin/tenants", body={
            "id": "bad", "name": "Bad", "verticals": ["builders"], "plan_id": "ghost",
        })
        self.assertEqual(r.status, 400)


if __name__ == "__main__":
    unittest.main()
