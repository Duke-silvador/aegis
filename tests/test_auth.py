import os
import time
import unittest
from aegis.auth import decode_token, issue_dev_token, require_role, AuthError, dev_mode_enabled
from tests.support import TEST_JWT_SECRET


class AuthTests(unittest.TestCase):
    def setUp(self):
        os.environ["AEGIS_DEV_AUTH"] = "1"
        os.environ["AEGIS_JWT_SECRET"] = TEST_JWT_SECRET

    def tearDown(self):
        os.environ.pop("AEGIS_DEV_AUTH", None)
        os.environ.pop("AEGIS_JWT_SECRET", None)

    def test_issue_and_decode_dev_token(self):
        tok = issue_dev_token("alice", "approver", "SYNTHETIC-RESTRICTED")
        claims = decode_token(tok)
        self.assertEqual(claims["sub"], "alice")
        self.assertEqual(claims["role"], "approver")
        self.assertEqual(claims["clearance"], "SYNTHETIC-RESTRICTED")

    def test_invalid_signature_rejected(self):
        tok = issue_dev_token("alice", "approver")
        # tamper signature
        bad = tok[:-2] + ("A" if tok[-1] != "A" else "B")
        with self.assertRaises(AuthError):
            decode_token(bad)

    def test_wrong_secret_rejected(self):
        tok = issue_dev_token("alice", "approver")
        os.environ["AEGIS_JWT_SECRET"] = "a-different-jwt-secret-that-is-32-bytes!"
        with self.assertRaises(AuthError):
            decode_token(tok)

    def test_expired_token_rejected(self):
        # manually craft expired via issue then decode path; easier to use internal
        from aegis.auth import _jwt_encode_hs256, DEV_SECRET
        payload = {"sub":"a","role":"approver","exp": int(time.time()) - 10}
        tok = _jwt_encode_hs256(payload, TEST_JWT_SECRET)
        with self.assertRaises(AuthError):
            decode_token(tok)

    def test_role_enforced(self):
        claims = {"sub": "a", "role": "viewer"}
        with self.assertRaises(AuthError):
            require_role(claims, ["approver", "admin"])
        require_role({"role":"admin"}, ["approver","admin"])  # no raise

    def test_dev_mode_required_for_issue(self):
        os.environ["AEGIS_DEV_AUTH"] = "0"
        with self.assertRaises(AuthError):
            issue_dev_token("a", "approver")

    def test_no_secret_no_dev_mode_fails(self):
        os.environ.pop("AEGIS_DEV_AUTH", None)
        os.environ.pop("AEGIS_JWT_SECRET", None)
        with self.assertRaises(AuthError):
            decode_token("a.b.c")
