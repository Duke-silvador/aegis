"""Guard against stale documentation claims.

These phrases were true before the auth/RBAC, two-person, signed-audit, and
SBOM work landed. They must not reappear in any document.
"""
import re
import unittest
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"

STALE_PHRASES = [
    "Real auth/RBAC for dashboard (SKIPPED",
    "SBOM + dependency scanning in CI (SKIPPED",
    "No API auth/RBAC in base demo",
    "No strong authn in base demo",
    "No authentication/authorization on dashboard API",
    "No authn/authz/RBAC on API",
    "No multi-person approval workflow",
    "No SBOM generation",
    "No SBOM/dependency scan in CI",
]


def _docs():
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(DOCS.glob("*.md"))}


class DocsConsistencyTests(unittest.TestCase):
    def test_no_stale_phrases_anywhere_in_docs(self):
        offenders = []
        for name, text in _docs().items():
            for phrase in STALE_PHRASES:
                if phrase in text:
                    offenders.append(f"{name}: {phrase}")
        self.assertEqual(offenders, [], "stale doc claims returned")

    def test_tasks_marks_auth_and_sbom_done(self):
        text = (DOCS / "TASKS.md").read_text(encoding="utf-8")
        self.assertRegex(text, r"(?i)auth[/ ]?rbac.*done")
        self.assertRegex(text, r"(?i)sbom.*done")

    def test_threat_model_reflects_current_auth_controls(self):
        text = (DOCS / "THREAT-MODEL.md").read_text(encoding="utf-8").lower()
        for phrase in ["jwt", "two-person", "signed audit"]:
            self.assertIn(phrase, text, phrase)

    def test_no_doc_claims_zero_auth_without_context(self):
        # Guard the specific stale sentence used in the old threat model table.
        for name, text in _docs().items():
            self.assertNotIn("no strong authn", text.lower(), name)
            self.assertNotIn("no api auth", text.lower(), name)


if __name__ == "__main__":
    unittest.main()
