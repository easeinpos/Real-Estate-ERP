import unittest

from reps_bff.app import Dispatcher, build_dispatcher
from reps_bff.backend.memory import InMemoryBackend
from reps_bff.ratelimit import RateLimiter
from reps_bff.seed import seed_demo

from .util import Client, logged_in


def _dispatcher_with_limiter(limiter: RateLimiter) -> Dispatcher:
    backend = InMemoryBackend()
    seed_demo(backend)
    return Dispatcher(backend, limiter=limiter)


class RateLimitTest(unittest.TestCase):
    def test_authenticated_calls_are_limited(self):
        # capacity 2, no refill -> the 3rd authenticated call is throttled.
        d = _dispatcher_with_limiter(RateLimiter(rate_per_sec=0, capacity=2))
        c = Client(d)
        c.login("gfs", "sara")           # public, not limited
        self.assertEqual(c.get("/api/me").status, 200)
        self.assertEqual(c.get("/api/me").status, 200)
        self.assertEqual(c.get("/api/me").status, 429)

    def test_limit_is_per_principal(self):
        d = _dispatcher_with_limiter(RateLimiter(rate_per_sec=0, capacity=2))
        a = Client(d); a.login("gfs", "sara")
        b = Client(d); b.login("gfs", "ali")
        a.get("/api/me"); a.get("/api/me")
        self.assertEqual(a.get("/api/me").status, 429)
        self.assertEqual(b.get("/api/me").status, 200)  # different user unaffected


class AuditTest(unittest.TestCase):
    def test_mutations_are_audited(self):
        admin = Client(); admin.login("gfs", "admin")
        admin.post("/api/projects", body={"name": "Skyview Towers"})
        entries = admin.get("/api/audit").body["entries"]
        actions = {e["action"] for e in entries}
        self.assertIn("project.create", actions)
        self.assertIn("auth.login", actions)

    def test_payment_audit_includes_gl_reference(self):
        d = build_dispatcher()
        accounts = logged_in("gfs", "ali", d)
        accounts.post("/api/bookings/BK-0001/payments",
                      body={"amount": "5000", "received_on": "2025-03-01", "mode": "Cash"})
        # audit:read is restricted to admins/managers, so read as admin.
        admin = logged_in("gfs", "admin", d)
        entries = admin.get("/api/audit").body["entries"]
        payment = next(e for e in entries if e["action"] == "payment.record")
        self.assertTrue(payment["meta"]["gl_ref"].startswith("PE-"))
        self.assertEqual(payment["meta"]["amount"], "5,000.00")


if __name__ == "__main__":
    unittest.main()
