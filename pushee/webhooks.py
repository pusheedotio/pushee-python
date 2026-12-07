"""Webhook signature verification and the identity hash."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from typing import Any, List, Optional, Union

from .errors import WebhookSignatureError

DEFAULT_TOLERANCE = 300
SIGNATURE_HEADER = "Pushee-Signature"

_DIGITS = re.compile(r"[0-9]+")
_Payload = Union[bytes, bytearray, str]


def _as_bytes(payload: _Payload) -> bytes:
    if isinstance(payload, str):
        return payload.encode("utf-8")
    return bytes(payload)


def _hmac_hex(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def sign(payload: _Payload, secret: str, timestamp: Optional[int] = None) -> str:
    """Build a ``Pushee-Signature`` header value for ``payload`` (useful in tests)."""
    t = int(time.time()) if timestamp is None else int(timestamp)
    return "t=%d,v1=%s" % (t, _hmac_hex(secret, b"%d." % t + _as_bytes(payload)))


def verify(
    payload: _Payload,
    header: Optional[str],
    secret: str,
    tolerance: int = DEFAULT_TOLERANCE,
    now: Optional[float] = None,
) -> bool:
    """True when ``header`` is a valid signature of the raw ``payload`` bytes.

    Accepts the request when any ``v1`` matches (a rotation with a grace period
    sends two) and the timestamp is within ``tolerance`` seconds of ``now``.
    """
    timestamp: Optional[str] = None
    signatures: List[str] = []
    for part in (header or "").split(","):
        key, _, value = part.strip().partition("=")
        if key == "t":
            timestamp = value
        elif key == "v1" and value:
            signatures.append(value)

    if timestamp is None or not _DIGITS.fullmatch(timestamp) or not signatures:
        return False
    current = time.time() if now is None else now
    if abs(current - int(timestamp)) > tolerance:
        return False

    expected = _hmac_hex(secret, timestamp.encode("ascii") + b"." + _as_bytes(payload)).encode("ascii")
    matched = False
    for signature in signatures:
        # Check every candidate so the time taken does not depend on which matched.
        if hmac.compare_digest(expected, signature.encode("utf-8")):
            matched = True
    return matched


def construct_event(
    payload: _Payload,
    header: Optional[str],
    secret: str,
    tolerance: int = DEFAULT_TOLERANCE,
    now: Optional[float] = None,
) -> Any:
    """Verify the signature and return the parsed event.

    Raises ``WebhookSignatureError`` when the signature is invalid or the body
    is not JSON.
    """
    if not verify(payload, header, secret, tolerance=tolerance, now=now):
        raise WebhookSignatureError("The Pushee-Signature header does not match the payload")
    try:
        return json.loads(_as_bytes(payload).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        raise WebhookSignatureError("The webhook payload is not valid JSON") from e


def identity_hash(external_id: str, identity_secret: str) -> str:
    """Lowercase hex HMAC-SHA256 of ``external_id`` keyed with the project's identity secret.

    Compute it on your server and hand it to the app, which passes it to the
    SDK's identity call so Pushee can verify the user.
    """
    return _hmac_hex(identity_secret, external_id.encode("utf-8"))


class Webhook:
    """Namespace mirroring the functions above (``pushee.Webhook.verify(...)``)."""

    verify = staticmethod(verify)
    construct_event = staticmethod(construct_event)
    sign = staticmethod(sign)
