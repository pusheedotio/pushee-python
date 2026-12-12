"""The ``Pushee`` client."""

from __future__ import annotations

import os
import time
from typing import Any, Callable, Optional

from ._http import API_URL, HttpClient, Transport, urllib_transport
from .errors import PusheeError
from .resources import (
    Attributes,
    EmailContacts,
    Emails,
    Events,
    Imports,
    Inbox,
    InAppMessages,
    Journeys,
    LiveActivities,
    Media,
    Notifications,
    Recurrences,
    Segments,
    Sms,
    SubscriberOperations,
    Subscribers,
    Templates,
    Users,
    Webhooks,
    WhatsApp,
)


class Pushee:
    """Client for the Pushee REST API.

    >>> client = Pushee(api_key="sk_...")
    >>> client.notifications.create(title="Hello", all=True)

    ``api_key`` falls back to ``PUSHEE_API_KEY``.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        timeout: float = 30.0,
        max_retries: int = 2,
        max_retry_delay: float = 60.0,
        transport: Optional[Transport] = None,
        sleep: Optional[Callable[[float], None]] = None,
        _base_url: str = API_URL,  # test seam only
    ) -> None:
        key = api_key or os.environ.get("PUSHEE_API_KEY")
        if not key:
            raise PusheeError("No API key: pass api_key=... or set PUSHEE_API_KEY")
        self._http = HttpClient(
            api_key=key,
            base_url=_base_url,
            timeout=timeout,
            max_retries=max_retries,
            max_retry_delay=max_retry_delay,
            transport=transport or urllib_transport,
            sleep=sleep or time.sleep,
        )

        self.notifications = Notifications(self._http)
        self.templates = Templates(self._http)
        self.segments = Segments(self._http)
        self.subscribers = Subscribers(self._http)
        self.users = Users(self._http)
        self.events = Events(self._http)
        self.webhooks = Webhooks(self._http)
        self.imports = Imports(self._http)
        self.media = Media(self._http)
        self.recurrences = Recurrences(self._http)
        self.in_app_messages = InAppMessages(self._http)
        self.inbox = Inbox(self._http)
        self.subscriber_operations = SubscriberOperations(self._http)
        self.attributes = Attributes(self._http)
        # Extras
        self.journeys = Journeys(self._http)
        self.sms = Sms(self._http)
        self.emails = Emails(self._http)
        self.email_contacts = EmailContacts(self._http)
        self.live_activities = LiveActivities(self._http)
        self.whatsapp = WhatsApp(self._http)

    def ping(self) -> Any:
        """Check the key; returns ``{"project": "<id>"}``."""
        return self._http.request("GET", "ping")

    def request(self, method: str, path: str, *, query: Any = None, body: Any = None,
                idempotency_key: Optional[str] = None) -> Any:
        """Call an endpoint the SDK has no method for (``path`` is relative to ``/api/v1``)."""
        return self._http.request(method, path, query=query, body=body, idempotency_key=idempotency_key)

    def __repr__(self) -> str:
        return "Pushee()"
