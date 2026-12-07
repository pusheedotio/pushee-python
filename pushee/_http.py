"""HTTP plumbing: transport, retries, error mapping. Internal."""

from __future__ import annotations

import email.utils
import json
import random
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any, Callable, Dict, Mapping, NamedTuple, Optional, Union

from ._version import __version__
from .errors import APIConnectionError, APITimeoutError, error_for_status

API_URL = "https://pushee.io/api/v1"
USER_AGENT = "pushee-python/%s" % __version__

_RETRYABLE_5XX = (500, 502, 503, 504)
_SAFE_METHODS = ("GET", "PUT", "PATCH", "DELETE")


class TransportResponse(NamedTuple):
    status: int
    headers: Dict[str, str]  # lower-case names
    body: bytes


# (method, url, headers, body, timeout) -> TransportResponse.
# Raise APIConnectionError / APITimeoutError when there is no HTTP answer.
Transport = Callable[[str, str, Dict[str, str], Optional[bytes], float], TransportResponse]


def urllib_transport(
    method: str, url: str, headers: Dict[str, str], body: Optional[bytes], timeout: float
) -> TransportResponse:
    """Default transport built on urllib.request."""
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return TransportResponse(
                response.status,
                {k.lower(): v for k, v in response.headers.items()},
                response.read(),
            )
    except urllib.error.HTTPError as e:
        try:
            data = e.read()
        finally:
            e.close()
        return TransportResponse(e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, data)
    except (socket.timeout, TimeoutError) as e:
        raise APITimeoutError("The request to Pushee timed out") from e
    except urllib.error.URLError as e:
        if isinstance(e.reason, (socket.timeout, TimeoutError)):
            raise APITimeoutError("The request to Pushee timed out") from e
        raise APIConnectionError("Could not reach Pushee: %s" % (e.reason,)) from e
    except OSError as e:
        raise APIConnectionError("Could not reach Pushee: %s" % (e,)) from e


def encode_path(*segments: Any) -> str:
    """Percent-encode each segment like PHP's rawurlencode (``user/42`` -> ``user%2F42``)."""
    return "/".join(urllib.parse.quote(str(s), safe="") for s in segments)


def build_query(params: Optional[Mapping[str, Any]]) -> str:
    if not params:
        return ""
    pairs = []
    for key, value in params.items():
        if value is None:
            continue
        if isinstance(value, bool):
            value = "true" if value else "false"
        pairs.append((key, str(value)))
    return urllib.parse.urlencode(pairs, quote_via=urllib.parse.quote) if pairs else ""


def parse_retry_after(value: Optional[str], now: Callable[[], float] = time.time) -> Optional[float]:
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        return None
    if when is None:
        return None
    return max(0.0, when.timestamp() - now())


def new_idempotency_key() -> str:
    return str(uuid.uuid4())


class HttpClient:
    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        timeout: float,
        max_retries: int,
        max_retry_delay: float,
        transport: Transport,
        sleep: Callable[[float], None],
    ) -> None:
        self._api_key = api_key
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max(0, int(max_retries))
        self.max_retry_delay = max_retry_delay
        self._transport = transport
        self._sleep = sleep

    def __repr__(self) -> str:  # never show the key
        return "HttpClient()"

    def _backoff(self, attempt: int) -> float:
        base = min(0.5 * (2 ** attempt), 8.0)
        return base * random.uniform(0.75, 1.25)

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Optional[Mapping[str, Any]] = None,
        body: Any = None,
        idempotency_key: Optional[str] = None,
        raw_text: bool = False,
    ) -> Any:
        method = method.upper()
        url = self.base_url + "/" + path.lstrip("/")
        qs = build_query(query)
        if qs:
            url += "?" + qs

        headers = {
            "Authorization": "Bearer " + self._api_key,
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        data: Optional[bytes] = None
        if body is not None:
            data = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        repeatable = method in _SAFE_METHODS or bool(idempotency_key)
        attempt = 0
        while True:
            try:
                response = self._transport(method, url, dict(headers), data, self.timeout)
            except APIConnectionError:
                if repeatable and attempt < self.max_retries:
                    self._sleep(self._backoff(attempt))
                    attempt += 1
                    continue
                raise

            status = response.status
            if 200 <= status < 300:
                return _decode(response, raw_text)

            parsed = _decode_error_body(response)
            if status == 429:
                retry_after = parse_retry_after(response.headers.get("retry-after"))
                if (
                    attempt < self.max_retries
                    and (retry_after is None or retry_after <= self.max_retry_delay)
                ):
                    self._sleep(retry_after if retry_after is not None else self._backoff(attempt))
                    attempt += 1
                    continue
                raise error_for_status(status, parsed, response.headers, retry_after)

            if status in _RETRYABLE_5XX and repeatable and attempt < self.max_retries:
                retry_after = parse_retry_after(response.headers.get("retry-after"))
                if retry_after is None or retry_after <= self.max_retry_delay:
                    self._sleep(retry_after if retry_after is not None else self._backoff(attempt))
                    attempt += 1
                    continue

            raise error_for_status(status, parsed, response.headers)


def _decode(response: TransportResponse, raw_text: bool) -> Any:
    if response.status == 204 or not response.body:
        return "" if raw_text else None
    text = response.body.decode("utf-8")
    if raw_text:
        return text
    content_type = response.headers.get("content-type", "")
    if "json" in content_type or text[:1] in ("{", "["):
        return json.loads(text)
    return text


def _decode_error_body(response: TransportResponse) -> Union[Any, str, None]:
    if not response.body:
        return None
    text = response.body.decode("utf-8", errors="replace")
    try:
        return json.loads(text)
    except ValueError:
        return text
