"""Hash-chained audit log: any edit to history breaks verification.
Each record carries a synthetic classification label (default UNCLASSIFIED-SYNTHETIC).
Entries are signed with Ed25519 when a signing key is available (cryptography lib).
verify() checks hash chain AND signatures (when present)."""
import hashlib, json, time
from aegis.crypto_sign import load_private_key, public_key_b64, sign_hash, verify_signature, HAS_CRYPTO

def _h(b): return hashlib.sha256(json.dumps(b, sort_keys=True, default=str).encode()).hexdigest()

class AuditLog:
    def __init__(self, signing_key=None):
        self.entries = []
        self._signing_key = signing_key if signing_key is not None else load_private_key()
        self._signed = self._signing_key is not None
        self._pub = public_key_b64(self._signing_key)

    def record(self, agent, action, data, classification="UNCLASSIFIED-SYNTHETIC"):
        prev = self.entries[-1]["hash"] if self.entries else "GENESIS"
        body = {"ts": round(time.time(), 3), "agent": agent, "action": action, "data": data,
                "classification": classification, "prev": prev}
        if not self.entries:
            # Genesis records the signing mode explicitly. Unsigned mode is never a silent fallback.
            body["sig_mode"] = "ed25519" if self._signed else "unsigned"
        body["hash"] = _h(body)
        sig = sign_hash(self._signing_key, body["hash"]) if self._signed else None
        if sig:
            body["sig"] = sig
            body["sig_alg"] = "Ed25519"
            body["pub"] = self._pub
        self.entries.append(body)

    def verify(self):
        if not self.entries:
            return True
        # The instance key always wins; otherwise the genesis entry's recorded mode applies.
        mode = "ed25519" if self._signed else self.entries[0].get("sig_mode")
        if mode not in ("ed25519", "unsigned"):
            return False
        pinned_pub = self._pub or self.entries[0].get("pub")
        if mode == "ed25519" and not pinned_pub:
            return False
        prev = "GENESIS"
        for e in self.entries:
            expected = _h({k: v for k, v in e.items() if k not in ("hash", "sig", "sig_alg", "pub")})
            if e["prev"] != prev or e["hash"] != expected:
                return False
            if mode == "ed25519":
                # Every entry must be signed, by the pinned/first-entry key.
                if not e.get("sig") or e.get("sig_alg") != "Ed25519" or not e.get("pub"):
                    return False
                if e["pub"] != pinned_pub:
                    return False
                if self._pub is not None and e["pub"] != self._pub:
                    return False
                if not verify_signature(e["pub"], e["hash"], e["sig"]):
                    return False
            else:
                # Unsigned mode must be explicit and consistent: no partial signatures.
                if "sig" in e or "sig_alg" in e or "pub" in e:
                    return False
            prev = e["hash"]
        return True

    def dump(self, path):
        with open(path, "w") as f:
            for e in self.entries: f.write(json.dumps(e, default=str) + "\n")
