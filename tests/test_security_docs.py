import os
import subprocess
import sys
import unittest
import warnings
from pathlib import Path

import aegis.auth as auth
from tests.support import TEST_JWT_SECRET

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def _read(name):
    return (DOCS / name).read_text(encoding="utf-8")


class JwtTestSecretTests(unittest.TestCase):
    def test_test_secret_meets_minimum_length(self):
        self.assertGreaterEqual(len(TEST_JWT_SECRET.encode("utf-8")), 32)

    def test_test_secret_emits_no_insecure_key_warning(self):
        try:
            from jwt.warnings import InsecureKeyLengthWarning
        except Exception:
            self.skipTest("PyJWT not installed")
        os.environ["AEGIS_DEV_AUTH"] = "1"
        os.environ["AEGIS_JWT_SECRET"] = TEST_JWT_SECRET
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                auth.issue_dev_token("alice", "approver")
        finally:
            os.environ.pop("AEGIS_JWT_SECRET", None)
            os.environ.pop("AEGIS_DEV_AUTH", None)
        insecure = [w for w in caught if issubclass(w.category, InsecureKeyLengthWarning)]
        self.assertEqual(insecure, [], "test JWT secret is too short; PyJWT warns")


class ThirdPartyWarningFilterTests(unittest.TestCase):
    def test_starlette_deprecation_warning_is_filtered(self):
        code = "import tests; from fastapi.testclient import TestClient; print('ok')"
        env = dict(os.environ)
        env.pop("WEB_CONCURRENCY", None)
        for key in list(env):
            if key.startswith("AEGIS_SHARED_STATE_"):
                env.pop(key, None)
        p = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT),
                           capture_output=True, text=True, env=env)
        if "No module named 'fastapi'" in p.stderr:
            self.skipTest("fastapi not installed")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("StarletteDeprecationWarning", p.stderr)


class SecurityDocTests(unittest.TestCase):
    STALE = [
        "No authentication/authorization on dashboard API",
        "No authn/authz/RBAC on API",
        "No multi-person approval workflow",
        "No SBOM generation",
        "No SBOM/dependency scan in CI",
    ]

    def test_security_doc_removes_stale_claims(self):
        text = _read("SECURITY.md")
        for phrase in self.STALE:
            self.assertNotIn(phrase, text)

    def test_security_doc_matches_implemented_controls(self):
        text = _read("SECURITY.md").lower()
        for phrase in ["jwt", "two-person", "ed25519", "cyclonedx",
                       "single-worker", "persistence_failed"]:
            self.assertIn(phrase, text, phrase)

    def test_compliance_doc_lists_current_gaps(self):
        text = _read("COMPLIANCE-ALIGNMENT.md").lower()
        for phrase in ["jwt", "two-person", "signed audit", "single-worker"]:
            self.assertIn(phrase, text, phrase)

    def test_compliance_doc_does_not_claim_missing_auth(self):
        text = _read("COMPLIANCE-ALIGNMENT.md").lower()
        self.assertNotIn("no authentication", text)
        self.assertNotIn("no authn", text)


if __name__ == "__main__":
    unittest.main()
