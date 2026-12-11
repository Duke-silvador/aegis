"""Guard the CI workflow against unpinned third-party actions.

Every ``uses:`` that points at a third-party action must be pinned to a full
40-character commit SHA (with the human-readable version as a trailing
comment). Mutable tags such as ``@v4`` or ``@0.28.0`` are how the workflow
broke before: ``aquasecurity/trivy-action@0.28.0`` does not exist (the real tag
is ``v0.28.0``). A broken reference fails the whole workflow, so this test makes
the pinning rule mechanical.
"""
import re
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "ci.yml"
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
# owner/name@ref, capturing the ref (no comment, no whitespace)
USES_RE = re.compile(r"^\s*-?\s*uses:\s*(['\"]?)(?P<value>[^'\"\s#]+)\1(.*)$")


def _uses_values():
    values = []
    for line in WORKFLOW.read_text(encoding="utf-8").splitlines():
        match = USES_RE.match(line)
        if match:
            values.append(match.group("value"))
    return values


class CIWorkflowPinningTests(unittest.TestCase):
    def test_workflow_exists(self):
        self.assertTrue(WORKFLOW.is_file(), WORKFLOW)

    def test_every_third_party_action_is_sha_pinned(self):
        unpinned = []
        for value in _uses_values():
            if value.startswith("./"):  # local action in the repo
                continue
            if value.startswith("docker://"):  # image reference, not an action tag
                continue
            if "@" not in value:
                unpinned.append(f"{value} (no ref)")
                continue
            ref = value.rsplit("@", 1)[1]
            if not SHA_RE.match(ref):
                unpinned.append(value)
        self.assertEqual(unpinned, [], "third-party actions must be pinned to a 40-char SHA")

    def test_no_mutable_major_or_semver_tags(self):
        # Explicit guard for the failure that made CI red: a non-existent tag
        # like trivy-action@0.28.0 (the real tag is v0.28.0).
        offenders = [
            value for value in _uses_values()
            if re.search(r"@(v?\d+(\.\d+)*)$", value)
        ]
        self.assertEqual(offenders, [], "mutable version tags are not allowed; pin the SHA")

    def test_known_actions_are_present_and_pinned(self):
        pinned = {v.rsplit("@", 1)[0]: v.rsplit("@", 1)[1] for v in _uses_values() if "@" in v}
        expected = {
            "actions/checkout": "11bd71901bbe5b1630ceea73d27597364c9af683",
            "actions/setup-python": "a26af69be951a213d495a4c3e4e4022e16d87065",
            "actions/upload-artifact": "ea165f8d65b6e75b540449e92b4886f43607fa02",
            "hadolint/hadolint-action": "54c9adbab1582c2ef04b2016b760714a4bfde3cf",
            "aquasecurity/trivy-action": "57a97c7e7821a5776cebc9bb87c984fa69cba8f1",
            "sigstore/cosign-installer": "dc72c7d5c4d10cd6bcb8cf6e3fd625a9e5e537da",
        }
        for action, sha in expected.items():
            self.assertEqual(pinned.get(action), sha, action)


if __name__ == "__main__":
    unittest.main()
