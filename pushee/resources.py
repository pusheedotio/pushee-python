"""API resources, reached through ``Pushee`` attributes (``client.notifications`` ...)."""

from __future__ import annotations

import warnings
from typing import Any, Dict, Iterator, List, Mapping, Optional

from ._http import HttpClient, encode_path, new_idempotency_key
from .pagination import Page, auto_paginate
from .types import (
    Event,
    ImportCreateParams,
    NotificationCreateParams,
    SegmentParams,
    TemplateParams,
    WebhookCreateParams,
)

JSON = Dict[str, Any]


def _merge(params: Optional[Mapping[str, Any]], fields: Mapping[str, Any]) -> JSON:
    body: JSON = dict(params or {})
    body.update(fields)
    return body


class Unwrapped(Dict[str, Any]):
    """The object of an endpoint that answers ``{"data": {...}}`` (SMS, email, email contacts, Live
    Activities), unwrapped like the Node and PHP SDKs do.

    Up to 1.0 these methods returned the envelope; ``result["data"]`` and ``result.get("data")`` still
    return the object itself (with a ``DeprecationWarning``) when it has no ``data`` field of its own.
    """

    def __getitem__(self, key: str) -> Any:
        if key == "data" and not dict.__contains__(self, "data"):
            warnings.warn(
                'The {"data": ...} envelope is unwrapped since 1.1: use the result directly.',
                DeprecationWarning,
                stacklevel=2,
            )
            return self
        return dict.__getitem__(self, key)

    def get(self, key: str, default: Any = None) -> Any:  # type: ignore[override]
        if key == "data" and not dict.__contains__(self, "data"):
            return self[key]
        return dict.get(self, key, default)


def _unwrap(response: Any) -> Any:
    if isinstance(response, dict):
        inner = response.get("data")
        if isinstance(inner, dict):
            return Unwrapped(inner)
    return response


class ListResult(List[JSON]):
    """A plain list of the items plus ``truncated`` (``GET /segments`` returns at most 500)."""

    truncated: bool = False


class _Resource:
    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def _get(self, path: str, query: Optional[Mapping[str, Any]] = None) -> Any:
        return self._http.request("GET", path, query=query)

    def _page(self, path: str, query: Mapping[str, Any]) -> Page[JSON]:
        return Page.from_response(self._http.request("GET", path, query=query))

    def _iterate(self, path: str, query: Mapping[str, Any]) -> Iterator[JSON]:
        query = dict(query)
        start = query.pop("cursor", None)
        return auto_paginate(lambda cursor: self._page(path, dict(query, cursor=cursor)), start)

    def _data(self, path: str, query: Optional[Mapping[str, Any]] = None) -> List[JSON]:
        response = self._get(path, query) or {}
        result = ListResult(response.get("data") or [])
        result.truncated = bool(response.get("truncated", False))
        return result


class _CursorList(_Resource):
    """A resource with a cursor list at ``_list_path``."""

    _list_path = ""

    def list(self, *, limit: Optional[int] = None, cursor: Optional[str] = None, **filters: Any) -> Page[JSON]:
        """One page. Pass ``page.next_cursor`` as ``cursor`` for the next one."""
        return self._page(self._list_path, dict(filters, limit=limit, cursor=cursor))

    def iterate(self, *, limit: Optional[int] = None, cursor: Optional[str] = None, **filters: Any) -> Iterator[JSON]:
        """Yield every item of every page (``limit`` is the page size)."""
        return self._iterate(self._list_path, dict(filters, limit=limit, cursor=cursor))

    list_all = iterate


class Notifications(_CursorList):
    _list_path = "notifications"

    def create(
        self,
        params: Optional[NotificationCreateParams] = None,
        /,
        *,
        idempotency_key: Optional[str] = None,
        **fields: Any,
    ) -> JSON:
        """Create a notification (202; 200 on an idempotent replay).

        Without ``idempotency_key`` a random key is generated, so automatic
        retries never send twice.
        """
        return self._http.request(
            "POST",
            "notifications",
            body=_merge(params, fields),
            idempotency_key=idempotency_key or new_idempotency_key(),
        )

    def list(  # type: ignore[override]
        self,
        *,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        status: Optional[str] = None,
        **filters: Any,
    ) -> Page[JSON]:
        return super().list(limit=limit, cursor=cursor, status=status, **filters)

    def iterate(  # type: ignore[override]
        self,
        *,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
        status: Optional[str] = None,
        **filters: Any,
    ) -> Iterator[JSON]:
        return super().iterate(limit=limit, cursor=cursor, status=status, **filters)

    list_all = iterate

    def get(self, notification_id: str) -> JSON:
        return self._get("notifications/" + encode_path(notification_id))

    def cancel(self, notification_id: str) -> JSON:
        return self._http.request("POST", "notifications/%s/cancel" % encode_path(notification_id))

    def pick_winner(self, notification_id: str, variant: Optional[str] = None) -> JSON:
        """Send the winner of an A/B test now: ``variant`` (``"B"``) or the current leader."""
        body: JSON = {"variant": variant} if variant is not None else {}
        return self._http.request("POST", "notifications/%s/ab-test/winner" % encode_path(notification_id), body=body)


class _Crud(_Resource):
    _path = ""

    def list(self) -> List[JSON]:
        return self._data(self._path)

    def get(self, item_id: str) -> JSON:
        return self._get("%s/%s" % (self._path, encode_path(item_id)))

    def delete(self, item_id: str) -> None:
        self._http.request("DELETE", "%s/%s" % (self._path, encode_path(item_id)))


class Templates(_Crud):
    _path = "templates"

    def create(self, params: Optional[TemplateParams] = None, /, **fields: Any) -> JSON:
        return self._http.request("POST", self._path, body=_merge(params, fields))

    def update(self, template_id: str, params: Optional[TemplateParams] = None, /, **fields: Any) -> JSON:
        return self._http.request("PATCH", "templates/" + encode_path(template_id), body=_merge(params, fields))


class Segments(_Crud):
    _path = "segments"

    def create(self, params: Optional[SegmentParams] = None, /, **fields: Any) -> JSON:
        """Create a segment: ``name`` and ``definition`` (``{"match": ..., "rules": [...]}``)."""
        return self._http.request("POST", self._path, body=_merge(params, fields))

    def update(self, segment_id: str, params: Optional[SegmentParams] = None, /, **fields: Any) -> JSON:
        return self._http.request("PATCH", "segments/" + encode_path(segment_id), body=_merge(params, fields))


class Subscribers(_CursorList):
    """Filters for ``list``/``iterate``: external_id, identity_verified, status,
    platform, tag_key + tag_value, tag."""

    _list_path = "subscribers"

    def get(self, subscriber_id: str) -> JSON:
        return self._get("subscribers/" + encode_path(subscriber_id))

    def delete(self, subscriber_id: str) -> None:
        self._http.request("DELETE", "subscribers/" + encode_path(subscriber_id))

    def update_tags(self, subscriber_id: str, tags: Mapping[str, Optional[str]]) -> JSON:
        """Set tags; a ``None`` value removes the tag."""
        return self._http.request("PUT", "subscribers/%s/tags" % encode_path(subscriber_id), body={"tags": dict(tags)})

    def set_external_id(self, subscriber_id: str, external_id: Optional[str]) -> JSON:
        """Set the external id, or clear it with ``None``."""
        return self._http.request(
            "PUT", "subscribers/%s/external-id" % encode_path(subscriber_id), body={"external_id": external_id}
        )

    def lookup(self, external_ids: List[str], verified_only: Optional[bool] = None) -> JSON:
        """Find the devices behind external ids: ``{"data": [...], "missing": [...]}``."""
        body: JSON = {"external_ids": list(external_ids)}
        if verified_only is not None:
            body["verified_only"] = verified_only
        return self._http.request("POST", "subscribers/lookup", body=body)


class Users(_Resource):
    def get(self, external_id: str) -> JSON:
        return self._get("users/" + encode_path(external_id))

    def update_aliases(self, external_id: str, aliases: Mapping[str, Optional[str]]) -> JSON:
        return self._http.request(
            "PUT", "users/%s/aliases" % encode_path(external_id), body={"aliases": dict(aliases)}
        )

    def export(self, external_id: str) -> JSON:
        return self._get("users/%s/export" % encode_path(external_id))

    def erase(self, external_id: str) -> JSON:
        """Erase the user (GDPR); returns an erasure to poll with ``get_erasure``."""
        return self._http.request("DELETE", "users/" + encode_path(external_id))

    def get_erasure(self, erasure_id: str) -> JSON:
        return self._get("erasures/" + encode_path(erasure_id))


class Events(_Resource):
    def record(self, events: List[Event]) -> JSON:
        """Record 1 to 50 custom events; returns ``{"recorded": n}``."""
        return self._http.request("POST", "events", body={"events": list(events)})


class Webhooks(_Crud):
    _path = "webhooks"

    def create(self, params: Optional[WebhookCreateParams] = None, /, **fields: Any) -> JSON:
        """Create an endpoint; the answer holds its ``secret`` (shown once)."""
        return self._http.request("POST", self._path, body=_merge(params, fields))

    def update(self, webhook_id: str, params: Optional[Mapping[str, Any]] = None, /, **fields: Any) -> JSON:
        return self._http.request("PATCH", "webhooks/" + encode_path(webhook_id), body=_merge(params, fields))

    def rotate_secret(self, webhook_id: str, grace_period_hours: Optional[int] = None) -> JSON:
        body: JSON = {} if grace_period_hours is None else {"grace_period_hours": grace_period_hours}
        return self._http.request("POST", "webhooks/%s/rotate-secret" % encode_path(webhook_id), body=body)

    def test(self, webhook_id: str) -> JSON:
        """Send a ``webhook.test`` event; returns ``{"event_id", "delivery_id"}``."""
        return self._http.request("POST", "webhooks/%s/test" % encode_path(webhook_id))


class Imports(_Resource):
    def create(self, params: Optional[ImportCreateParams] = None, /, **fields: Any) -> JSON:
        """Queue a OneSignal CSV import (JSON body with ``csv``)."""
        return self._http.request("POST", "imports", body=_merge(params, fields))

    def get(self, import_id: str) -> JSON:
        return self._get("imports/" + encode_path(import_id))

    def errors(self, import_id: str) -> str:
        """The error report as CSV text."""
        return self._http.request("GET", "imports/%s/errors" % encode_path(import_id), raw_text=True)


# --- Extras ---------------------------------------------------------------


class Journeys(_CursorList):
    _list_path = "journeys"

    def get(self, journey_id: str) -> JSON:
        return self._get("journeys/" + encode_path(journey_id))

    def stats(self, journey_id: str) -> JSON:
        return self._get("journeys/%s/stats" % encode_path(journey_id))

    def enroll(self, journey_id: str, *, subscriber_id: Optional[str] = None, external_id: Optional[str] = None) -> JSON:
        return self._http.request(
            "POST", "journeys/%s/enroll" % encode_path(journey_id), body=_who(subscriber_id, external_id)
        )

    def exit(self, journey_id: str, *, subscriber_id: Optional[str] = None, external_id: Optional[str] = None) -> JSON:
        return self._http.request(
            "POST", "journeys/%s/exit" % encode_path(journey_id), body=_who(subscriber_id, external_id)
        )


def _who(subscriber_id: Optional[str], external_id: Optional[str]) -> JSON:
    body: JSON = {}
    if subscriber_id is not None:
        body["subscriber_id"] = subscriber_id
    if external_id is not None:
        body["external_id"] = external_id
    return body


class SmsSubscribers(_CursorList):
    """Filters for ``list``/``iterate``: phone, external_id, status."""

    _list_path = "sms/subscribers"

    def create(self, params: Optional[Mapping[str, Any]] = None, /, **fields: Any) -> JSON:
        return _unwrap(self._http.request("POST", self._list_path, body=_merge(params, fields)))

    def get(self, subscriber_id: str) -> JSON:
        return _unwrap(self._get("sms/subscribers/" + encode_path(subscriber_id)))

    def update(self, subscriber_id: str, params: Optional[Mapping[str, Any]] = None, /, **fields: Any) -> JSON:
        return _unwrap(self._http.request("PATCH", "sms/subscribers/" + encode_path(subscriber_id), body=_merge(params, fields)))

    def delete(self, subscriber_id: str) -> None:
        self._http.request("DELETE", "sms/subscribers/" + encode_path(subscriber_id))

    def update_tags(self, subscriber_id: str, tags: Mapping[str, Optional[str]]) -> JSON:
        return _unwrap(self._http.request(
            "PUT", "sms/subscribers/%s/tags" % encode_path(subscriber_id), body={"tags": dict(tags)}
        ))

    def set_external_id(self, subscriber_id: str, external_id: Optional[str]) -> JSON:
        return _unwrap(self._http.request(
            "PUT", "sms/subscribers/%s/external-id" % encode_path(subscriber_id), body={"external_id": external_id}
        ))


class Sms(_Resource):
    def __init__(self, http: HttpClient) -> None:
        super().__init__(http)
        self.subscribers = SmsSubscribers(http)

    def create(self, params: Optional[Mapping[str, Any]] = None, /, **fields: Any) -> JSON:
        """Send an SMS. The API keeps no idempotency record for SMS sends, so this call sends no
        ``Idempotency-Key`` and is never retried after a 5xx or a network error (it could deliver twice)."""
        if "idempotency_key" in fields:
            raise TypeError("sms.create() takes no idempotency_key: the API has no idempotency for SMS sends")
        return _unwrap(self._http.request("POST", "sms", body=_merge(params, fields)))

    send = create

    def get(self, sms_id: str) -> JSON:
        return _unwrap(self._get("sms/" + encode_path(sms_id)))

    # Pages of a send's messages have a fixed size: the API takes no ``limit`` here.
    def messages(self, sms_id: str, *, cursor: Optional[str] = None, **filters: Any) -> Page[JSON]:
        return self._page("sms/%s/messages" % encode_path(sms_id), dict(filters, cursor=cursor))

    def iterate_messages(self, sms_id: str, *, cursor: Optional[str] = None, **filters: Any) -> Iterator[JSON]:
        return self._iterate("sms/%s/messages" % encode_path(sms_id), dict(filters, cursor=cursor))

    def cancel(self, sms_id: str) -> JSON:
        return _unwrap(self._http.request("POST", "sms/%s/cancel" % encode_path(sms_id)))


class Emails(_CursorList):
    """Filters for ``list``/``iterate``: status, kind."""

    _list_path = "emails"

    def create(
        self, params: Optional[Mapping[str, Any]] = None, /, *, idempotency_key: Optional[str] = None, **fields: Any
    ) -> JSON:
        """Send an email; a random ``Idempotency-Key`` is generated when none is given."""
        return _unwrap(self._http.request(
            "POST", "emails", body=_merge(params, fields), idempotency_key=idempotency_key or new_idempotency_key()
        ))

    def get(self, email_id: str) -> JSON:
        return _unwrap(self._get("emails/" + encode_path(email_id)))

    def cancel(self, email_id: str) -> JSON:
        return _unwrap(self._http.request("POST", "emails/%s/cancel" % encode_path(email_id)))


class EmailContacts(_CursorList):
    """Filters for ``list``/``iterate``: email, external_id, status."""

    _list_path = "email-contacts"

    def create(self, params: Optional[Mapping[str, Any]] = None, /, **fields: Any) -> JSON:
        return _unwrap(self._http.request("POST", self._list_path, body=_merge(params, fields)))

    def get(self, contact_id: str) -> JSON:
        return _unwrap(self._get("email-contacts/" + encode_path(contact_id)))

    def update(self, contact_id: str, params: Optional[Mapping[str, Any]] = None, /, **fields: Any) -> JSON:
        return _unwrap(self._http.request("PATCH", "email-contacts/" + encode_path(contact_id), body=_merge(params, fields)))

    def delete(self, contact_id: str) -> None:
        self._http.request("DELETE", "email-contacts/" + encode_path(contact_id))


class LiveActivities(_Resource):
    def get(self, activity_id: str) -> JSON:
        return _unwrap(self._get("live-activities/" + encode_path(activity_id)))

    def get_update(self, update_id: str) -> JSON:
        return _unwrap(self._get("live-activity-updates/" + encode_path(update_id)))

    def start(
        self,
        activity_type: str,
        params: Optional[Mapping[str, Any]] = None,
        /,
        *,
        idempotency_key: Optional[str] = None,
        **fields: Any,
    ) -> JSON:
        return _unwrap(self._http.request(
            "POST",
            "live-activities/%s/start" % encode_path(activity_type),
            body=_merge(params, fields),
            idempotency_key=idempotency_key or new_idempotency_key(),
        ))

    def update(
        self,
        activity_id: str,
        params: Optional[Mapping[str, Any]] = None,
        /,
        *,
        idempotency_key: Optional[str] = None,
        **fields: Any,
    ) -> JSON:
        return _unwrap(self._http.request(
            "POST",
            "live-activities/%s/update" % encode_path(activity_id),
            body=_merge(params, fields),
            idempotency_key=idempotency_key or new_idempotency_key(),
        ))

    def end(
        self,
        activity_id: str,
        params: Optional[Mapping[str, Any]] = None,
        /,
        *,
        idempotency_key: Optional[str] = None,
        **fields: Any,
    ) -> JSON:
        return _unwrap(self._http.request(
            "POST",
            "live-activities/%s/end" % encode_path(activity_id),
            body=_merge(params, fields),
            idempotency_key=idempotency_key or new_idempotency_key(),
        ))
