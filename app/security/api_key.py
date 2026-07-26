"""
API key generation and hashing.

Keys are generated with `secrets.token_urlsafe` (high entropy, not user
chosen), so a fast deterministic hash (SHA-256) is safe to use for lookup —
see app/models/api_key.py for why this differs from password hashing.
The raw key is shown to the caller exactly once at creation time and never
stored; only its hash and a short display prefix persist.
"""

import hashlib
import secrets

KEY_PREFIX = "gw"
_SECRET_BYTES = 32


def generate_api_key() -> str:
    return f"{KEY_PREFIX}_{secrets.token_urlsafe(_SECRET_BYTES)}"


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def display_prefix(raw_key: str) -> str:
    """First 12 chars, shown in admin UIs/audit logs so a key can be
    identified without ever re-exposing the full secret."""
    return raw_key[:12]
