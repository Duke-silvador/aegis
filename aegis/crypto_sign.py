"""Ed25519 signing for audit entries. Key from env/file; never committed.
Graceful fallback if cryptography is unavailable."""
from __future__ import annotations

import base64, os
from typing import Any

try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
    from cryptography.hazmat.primitives import serialization
    HAS_CRYPTO = True
except Exception:
    Ed25519PrivateKey = None
    Ed25519PublicKey = None
    serialization = None
    HAS_CRYPTO = False


def _b64e(b: bytes) -> str:
    return base64.b64encode(b).decode('ascii')

def _b64d(s: str) -> bytes:
    return base64.b64decode(s.encode('ascii'))


def load_private_key() -> Any:
    if not HAS_CRYPTO:
        return None
    path = os.environ.get('AEGIS_AUDIT_SIGNING_KEY_FILE')
    if path and os.path.exists(path):
        data = open(path, 'rb').read()
        try:
            return serialization.load_pem_private_key(data, password=None)
        except Exception:
            # try raw seed
            seed = data.strip()
            if len(seed) == 32:
                return Ed25519PrivateKey.from_private_bytes(seed)
            return Ed25519PrivateKey.from_private_bytes(_b64d(seed.decode().strip()))
    b64 = os.environ.get('AEGIS_AUDIT_SIGNING_KEY_B64')
    if b64:
        seed = _b64d(b64.strip())
        return Ed25519PrivateKey.from_private_bytes(seed[:32])
    # demo/ephemeral key (NOT for production persistence) - allows offline demo
    return Ed25519PrivateKey.generate()


def public_key_b64(private_key: Any) -> str | None:
    if not HAS_CRYPTO or private_key is None:
        return None
    pub = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return _b64e(pub)


def sign_hash(private_key: Any, hash_hex: str) -> str | None:
    if not HAS_CRYPTO or private_key is None:
        return None
    sig = private_key.sign(hash_hex.encode('utf-8'))
    return _b64e(sig)


def verify_signature(pub_b64: str, hash_hex: str, sig_b64: str) -> bool:
    if not HAS_CRYPTO:
        return False
    try:
        pub = Ed25519PublicKey.from_public_bytes(_b64d(pub_b64))
        pub.verify(_b64d(sig_b64), hash_hex.encode('utf-8'))
        return True
    except Exception:
        return False
