"""TypedDicts for the main request parameters.

They document the fields the API accepts; plain dicts work too, and extra keys
are sent unchanged (forward compatibility). Responses are plain dicts as the
API returns them.
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional, TypedDict, Union


class NotificationAction(TypedDict):
    """An action button: the API accepts exactly ``id`` and ``title``."""

    id: str
    title: str


class ScheduleNow(TypedDict):
    mode: Literal["now"]


class ScheduleAt(TypedDict):
    mode: Literal["at"]
    at: str


class _ScheduleLocalRequired(TypedDict):
    mode: Literal["local"]
    time: str


class ScheduleLocal(_ScheduleLocalRequired, total=False):
    date: str


Schedule = Union[ScheduleNow, ScheduleAt, ScheduleLocal]


class FilterRule(TypedDict, total=False):
    field: str
    op: str
    value: Any


class FilterDefinition(TypedDict, total=False):
    match: Literal["all", "any"]
    rules: List[FilterRule]


class NotificationCreateParams(TypedDict, total=False):
    """Body of ``POST /notifications``. Exactly one targeting field is required."""

    title: str
    body: str
    image_url: str
    data: Dict[str, Any]
    actions: List[NotificationAction]
    collapse_id: str
    thread_id: str
    ios_interruption_level: Literal["passive", "active", "time-sensitive", "critical"]
    android_channel_id: str
    # Targeting
    all: bool
    subscriber_ids: List[str]
    external_ids: List[str]
    segment_id: str
    filters: FilterDefinition
    # Delivery
    schedule: Schedule
    localized: Dict[str, Dict[str, Any]]
    template_id: str
    throttle_per_minute: int
    ignore_frequency_cap: bool
    # A/B tests
    variants: List[Dict[str, Any]]
    ab_test: Dict[str, Any]


class TemplateParams(TypedDict, total=False):
    name: str
    title: str
    body: Optional[str]
    image_url: Optional[str]
    data: Optional[Dict[str, Any]]
    actions: Optional[List[NotificationAction]]
    collapse_id: Optional[str]
    thread_id: Optional[str]
    ios_interruption_level: Optional[str]
    android_channel_id: Optional[str]
    localized: Optional[Dict[str, Dict[str, Any]]]


class SegmentParams(TypedDict, total=False):
    name: str
    definition: FilterDefinition


class _EventRequired(TypedDict):
    name: str


class Event(_EventRequired, total=False):
    """One custom event: give ``subscriber_id`` or ``external_id``."""

    subscriber_id: str
    external_id: str
    properties: Dict[str, Union[str, int, float, bool, None]]
    value: float
    notification: str


class WebhookCreateParams(TypedDict, total=False):
    url: str
    events: List[str]
    description: Optional[str]
    enabled: bool


class ImportCreateParams(TypedDict, total=False):
    platform: Literal["ios", "android"]
    app_identifier: str
    csv: str
    file_name: str
