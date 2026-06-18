"""AES-256-GCM encryption for API keys."""
from __future__ import annotations

import base64
import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def _derive_key(encryption_key: str) -> bytes:
    """Derive a 32-byte key from the encryption secret via SHA-256."""
    return hashlib.sha256(encryption_key.encode("utf-8")).digest()


def encrypt(plaintext: str, encryption_key: str) -> str:
    """Encrypt plaintext with AES-256-GCM, return base64(nonce+ciphertext+tag)."""
    key = _derive_key(encryption_key)
    nonce = os.urandom(12)
    aesgcm = AESGCM(key)
    ct = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ct).decode("utf-8")


def decrypt(encrypted: str, encryption_key: str) -> str:
    """Decrypt AES-256-GCM base64 payload."""
    key = _derive_key(encryption_key)
    raw = base64.b64decode(encrypted)
    nonce, ct = raw[:12], raw[12:]
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, ct, None).decode("utf-8")


def mask(value: str, visible: int = 4) -> str:
    """Return masked representation: ****abcd."""
    if len(value) <= visible:
        return "*" * len(value)
    return "*" * (len(value) - visible) + value[-visible:]
