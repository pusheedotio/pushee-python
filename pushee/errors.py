"""Typed exceptions raised by the Pushee SDK."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional


class PusheeError(Exception):
    """Base class of every error the SDK raises."""


class APIError(PusheeError):
    """The API answered with a non-2xx status."""

    def __init__(
        self,
        message: str,
        *,
        status: int,
        code: Optional[str] = None,
        errors: Optional[Dict[str, List[str]]] = None,
        body: Any = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.errors: Dict[str, List[str]] = errors or {}
        self.body = body
        self.headers: Dict[str, str] = dict(headers or {})

    def __repr__(self) -> str:
        return "%s(status=%d, message=%r, code=%r)" % (
            type(self).__name__,
            self.status,
            self.message,
            self.code,
        )


# Alias with the spelling used by the other Pushee SDKs.
ApiError = APIError


class AuthenticationError(APIError):
    """401: missing, unknown, revoked or wrong-type REST key."""


class QuotaExceededError(APIError):
    """402: a push, SMS, email or subscriber limit was reached (see ``code``)."""


class PermissionDeniedError(APIError):
    """403."""


class MissingScopeError(PermissionDeniedError):
    """403: the REST key lacks the operation's scope (``required_scope``, e.g. ``notifications:write``)."""

    def __init__(self, message: str, *, required_scope: str, **kwargs: Any) -> None:
        super().__init__(message, **kwargs)
        self.required_scope = required_scope


class NotFoundError(APIError):
    """404."""


class ConflictError(APIError):
    """409 (see ``code``)."""


class ValidationError(APIError):
    """422; ``errors`` maps a field to its messages."""


class RateLimitError(APIError):
    """429; ``retry_after`` is the advised wait in seconds, or None."""

    def __init__(self, message: str, *, retry_after: Optional[float] = None, **kwargs: Any) -> None:
        super().__init__(message, **kwargs)
        self.retry_after = retry_after


class ServerError(APIError):
    """5xx."""


class APIConnectionError(PusheeError):
    """The request did not get an HTTP answer (DNS, refused, reset, ...)."""


class APITimeoutError(APIConnectionError):
    """The request timed out."""


class WebhookSignatureError(PusheeError):
    """A webhook's ``Pushee-Signature`` did not verify, or its body is not JSON."""


_BY_STATUS = {
    401: AuthenticationError,
    402: QuotaExceededError,
    403: PermissionDeniedError,
    404: NotFoundError,
    409: ConflictError,
    422: ValidationError,
    429: RateLimitError,
}


def error_for_status(
    status: int,
    body: Any,
    headers: Mapping[str, str],
    retry_after: Optional[float] = None,
) -> APIError:
    message = "HTTP %d" % status
    code: Optional[str] = None
    errors: Dict[str, List[str]] = {}
    if isinstance(body, dict):
        if isinstance(body.get("message"), str) and body["message"]:
            message = body["message"]
        if isinstance(body.get("code"), str):
            code = body["code"]
        if isinstance(body.get("errors"), dict):
            errors = {
                str(k): [str(m) for m in v] if isinstance(v, list) else [str(v)]
                for k, v in body["errors"].items()
            }

    kwargs: Dict[str, Any] = dict(status=status, code=code, errors=errors, body=body, headers=headers)
    if status == 403 and isinstance(body, dict) and isinstance(body.get("required_scope"), str):
        return MissingScopeError(message, required_scope=body["required_scope"], **kwargs)
    if status == 429:
        return RateLimitError(message, retry_after=retry_after, **kwargs)
    cls = _BY_STATUS.get(status)
    if cls is None:
        cls = ServerError if status >= 500 else APIError
    return cls(message, **kwargs)
