import base64, os, tempfile, unittest
from unittest import mock

try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    HAS_CRYPTO = True
except Exception:
    HAS_CRYPTO = False

from aegis.audit import AuditLog, _h


@unittest.skipUnless(HAS_CRYPTO, "cryptography not installed")
class SignedAuditTests(unittest.TestCase):
    def _key(self):
        return Ed25519PrivateKey.generate()

    def test_signed_entries_verify(self):
        audit = AuditLog(signing_key=self._key())
        audit.record("agent", "ACTION", {"x": 1})
        audit.record("agent", "ACTION2", {"y": 2})
        self.assertTrue(audit.verify())
        self.assertIn("sig", audit.entries[0])
        self.assertEqual(audit.entries[0]["sig_alg"], "Ed25519")

    def test_tamper_breaks_signature_and_hash(self):
        audit = AuditLog(signing_key=self._key())
        audit.record("agent", "ACTION", {"x": 1})
        audit.entries[0]["data"]["x"] = 999
        self.assertFalse(audit.verify())

    def test_wrong_key_signature_fails_verification(self):
        audit = AuditLog(signing_key=self._key())
        audit.record("agent", "ACTION", {"x": 1})
        # replace pub key with a different key's pub
        other = self._key()
        pub = base64.b64encode(other.public_key().public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw)).decode()
        audit.entries[0]["pub"] = pub
        self.assertFalse(audit.verify())

    def test_tampered_signature_fails(self):
        audit = AuditLog(signing_key=self._key())
        audit.record("agent", "ACTION", {"x": 1})
        sig = audit.entries[0]["sig"]
        audit.entries[0]["sig"] = ("A" if sig[0] != "A" else "B") + sig[1:]
        self.assertFalse(audit.verify())

    def test_stripped_signatures_fail_verification(self):
        audit = AuditLog(signing_key=self._key())
        audit.record("agent", "ACTION", {"x": 1})
        audit.record("agent", "ACTION2", {"y": 2})
        for e in audit.entries:
            for field in ("sig", "sig_alg", "pub"):
                e.pop(field, None)
        self.assertFalse(audit.verify())

    def test_swapped_pub_key_across_entries_fails(self):
        audit = AuditLog(signing_key=self._key())
        audit.record("agent", "ACTION", {"x": 1})
        audit.record("agent", "ACTION2", {"y": 2})
        other = self._key()
        other_pub = base64.b64encode(other.public_key().public_bytes(
            encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw)).decode()
        # Re-sign the entry with the other key so the swapped key is internally valid;
        # only the pinned-key check can catch this.
        audit.entries[1]["pub"] = other_pub
        audit.entries[1]["sig"] = base64.b64encode(
            other.sign(audit.entries[1]["hash"].encode("utf-8"))).decode()
        self.assertFalse(audit.verify())

    def test_signed_log_rejects_missing_sig_when_reopened_without_key(self):
        audit = AuditLog(signing_key=self._key())
        audit.record("agent", "ACTION", {"x": 1})
        reopened = AuditLog()
        reopened.entries = [dict(e) for e in audit.entries]
        reopened._signing_key = None
        reopened._pub = None
        # genesis records signed mode, so stripping a signature must fail even without a local key
        reopened.entries[0].pop("sig", None)
        self.assertFalse(reopened.verify())

    def test_unsigned_mode_requires_explicit_genesis_setting(self):
        with mock.patch("aegis.audit.load_private_key", return_value=None):
            audit = AuditLog()
        audit.record("agent", "ACTION", {"x": 1})
        self.assertFalse(any("sig" in e for e in audit.entries))
        self.assertEqual(audit.entries[0].get("sig_mode"), "unsigned")
        self.assertTrue(audit.verify())

    def test_legacy_unsigned_chain_without_genesis_mode_rejected(self):
        # Build a structurally valid hash chain with no signatures and no recorded mode.
        body = {"ts": 1.0, "agent": "a", "action": "b", "data": {}, "classification": "UNCLASSIFIED-SYNTHETIC", "prev": "GENESIS"}
        body["hash"] = _h(body)
        audit = AuditLog(signing_key=self._key())
        audit.entries = [body]
        self.assertFalse(audit.verify())

    def test_key_loaded_from_env_b64_seed(self):
        key = self._key()
        seed = key.private_bytes(encoding=serialization.Encoding.Raw,
                                 format=serialization.PrivateFormat.Raw,
                                 encryption_algorithm=serialization.NoEncryption())
        os.environ["AEGIS_AUDIT_SIGNING_KEY_B64"] = base64.b64encode(seed).decode()
        try:
            audit = AuditLog()  # loads from env
            audit.record("a","b",{"c":1})
            self.assertTrue(audit.verify())
            self.assertIn("sig", audit.entries[0])
        finally:
            os.environ.pop("AEGIS_AUDIT_SIGNING_KEY_B64", None)
