"""Time-based one-time passwords (RFC 6238): the 6 digits an authenticator app shows."""

import base64
import hashlib
import hmac
import time


def decode_secret(secret: str) -> bytes:
    """Turn the Base32 text a site shows ("JBSW Y3DP ...") into bytes."""
    text = secret.replace(" ", "").replace("-", "").rstrip("=").upper()
    return base64.b32decode(text + "=" * (-len(text) % 8))


def totp(key: bytes, now: float | None = None) -> str:
    # Both sides count the 30-second steps since 1970, so they agree without talking.
    step = int(time.time() if now is None else now) // 30
    digest = hmac.new(key, step.to_bytes(8, "big"), hashlib.sha1).digest()

    # The last 4 bits say which 4 bytes of the digest to use.
    start = digest[-1] & 0x0F
    number = int.from_bytes(digest[start : start + 4], "big") & 0x7FFFFFFF
    return f"{number % 1_000_000:06d}"
