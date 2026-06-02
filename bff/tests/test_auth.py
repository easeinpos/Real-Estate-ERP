import unittest

from reps_bff.auth import hash_password, verify_password

from .util import Client


class PasswordHashTest(unittest.TestCase):
    def test_roundtrip(self):
        h = hash_password("s3cret")
        self.assertTrue(verify_password("s3cret", h))
        self.assertFalse(verify_password("wrong", h))

    def test_unique_salts(self):
        self.assertNotEqual(hash_password("x"), hash_password("x"))


class LoginTest(unittest.TestCase):
    def setUp(self):
        self.c = Client()

    def test_login_success(self):
        r = self.c.login("gfs", "sara")
        self.assertEqual(r.status, 200)
        self.assertIn("token", r.body)
        self.assertEqual(r.body["user"]["roles"], ["Sales Officer"])

    def test_bad_password(self):
        self.assertEqual(self.c.login("gfs", "sara", "nope").status, 401)

    def test_unknown_tenant_is_generic_401(self):
        r = self.c.login("ghost", "sara")
        self.assertEqual(r.status, 401)

    def test_requires_auth(self):
        self.assertEqual(self.c.get("/api/me", token=None).status, 401)

    def test_me_and_logout(self):
        self.c.login("gfs", "sara")
        self.assertEqual(self.c.get("/api/me").status, 200)
        self.assertEqual(self.c.post("/api/auth/logout").status, 204)
        # token revoked
        self.assertEqual(self.c.get("/api/me").status, 401)

    def test_health_is_public(self):
        self.assertEqual(self.c.get("/api/health", token=None).status, 200)

    def test_unknown_route_404_vs_405(self):
        self.assertEqual(self.c.get("/api/nope", token=None).status, 404)
        # /api/auth/login exists for POST -> GET should be 405
        self.assertEqual(self.c.get("/api/auth/login", token=None).status, 405)


if __name__ == "__main__":
    unittest.main()
