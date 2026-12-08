import base64, os, tempfile, unittest

try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    HAS_CRYPTO = True
except Exception:
    HAS_CRYPTO = False

from aegis.audit import AuditLog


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
