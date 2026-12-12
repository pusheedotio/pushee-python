# Pushee Python SDK

[![CI](https://github.com/pusheedotio/pushee-python/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/pusheedotio/pushee-python/actions/workflows/ci.yml)

Server-side client for the [Pushee](https://pushee.io) REST API (`/api/v1`): send notifications, manage
subscribers, segments, templates and webhooks, verify webhook signatures and compute identity hashes.

- Python 3.9+, standard library only (no dependencies)
- Typed (`py.typed`, TypedDicts for the main parameters)
- Automatic retries with `Retry-After`, automatic idempotency keys for creates
- Generator-based auto-paging

## Install

```bash
pip install pushee
```

## Configure

```python
import os

from pushee import Pushee

client = Pushee(
    api_key=os.environ["PUSHEE_API_KEY"],  # the REST key (sk_...); omit to read PUSHEE_API_KEY
)
```

| Option | Default | Meaning |
| --- | --- | --- |
| `api_key` | `PUSHEE_API_KEY` | The REST key (`sk_...`). Keep it on your server |
| `timeout` | `30` | Seconds per attempt |
| `max_retries` | `2` | Retries after the first attempt |
| `max_retry_delay` | `60` | A `Retry-After` longer than this is not waited for: `RateLimitError` is raised at once |
| `transport` | urllib | `(method, url, headers, body, timeout) -> TransportResponse`, for proxies or tests |
| `sleep` | `time.sleep` | Used between retries; replace it in tests |

The key never appears in `repr()` or error messages.

## Notifications

```python
n = client.notifications.create(
    title="Your order shipped",
    body="Track it in the app.",
    external_ids=["user-42"],
    data={"order_id": "1042"},
)

client.notifications.create({"title": "Hello", "all": True}, idempotency_key="order-1042")
client.notifications.create(title="Sale", segment_id="01J...", schedule={"mode": "local", "time": "09:00"})

client.notifications.get(n["id"])
client.notifications.cancel(n["id"])
client.notifications.pick_winner(n["id"], "B")   # A/B test: send variant B now (or omit for the leader)
client.notifications.retry_failed(n["id"])       # resend to devices whose delivery failed temporarily
```

Every field of `POST /notifications` can be passed, as a dict, as keyword arguments or both. Unknown keys are
sent unchanged.

## Images

Upload an image (JPEG, PNG, GIF or WebP, at most 5 MiB) and use its URL as `image_url`:

```python
with open("banner.png", "rb") as f:
    image = client.media.upload(f)   # also takes bytes, or a base64 / data: URL string

client.notifications.create(title="New arrivals", image_url=image["url"], all=True)
```

A file the API refuses raises `ValidationError` (it is not retried).

## Pagination

Cursor lists (notifications, subscribers, journeys, emails, email contacts, in-app messages, inbox, SMS and
WhatsApp subscribers, SMS messages) return a
`Page` with `data`, `next_cursor` and `has_more`:

```python
page = client.notifications.list(status="sent", limit=50)
for n in page:
    print(n["id"])
if page.has_more:
    page = client.notifications.list(status="sent", limit=50, cursor=page.next_cursor)
```

Or let the SDK walk every page lazily:

```python
for n in client.notifications.iterate(status="sent"):
    print(n["id"])

for s in client.subscribers.list_all(tag_key="plan", tag_value="pro"):
    ...
```

Templates, segments, webhooks, recurring notifications and attributes are short lists: `list()` returns the items directly.

## Other resources

```python
# Templates
t = client.templates.create(name="Order shipped", title="Your order shipped")
client.templates.update(t["id"], body=None)          # None clears a field
client.templates.list(); client.templates.get(t["id"]); client.templates.delete(t["id"])

# Segments
s = client.segments.create(name="Germany on iOS", definition={
    "match": "all",
    "rules": [{"field": "platform", "op": "eq", "value": "ios"}, {"field": "country", "op": "eq", "value": "DE"}],
})
client.segments.update(s["id"], name="DE iOS"); client.segments.delete(s["id"])

# Subscribers
client.subscribers.get("01J...")
client.subscribers.update_tags("01J...", {"plan": "pro", "trial": None})   # None removes a tag
client.subscribers.set_external_id("01J...", "user-42")                    # None clears it
client.subscribers.lookup(["user-42"], verified_only=True)
client.subscribers.delete("01J...")

# Users (GDPR)
client.users.get("user-42")
client.users.update_aliases("user-42", {"crm_id": "c-1"})
client.users.export("user-42")
erasure = client.users.erase("user-42")
client.users.get_erasure(erasure["id"])
client.users.get_consent("user-42", channel="email")
op = client.users.merge("guest-17", into="user-42")   # a subscriber operation

# Many devices at once (tag, untag, delete, export)
op = client.subscriber_operations.start(type="tag", key="vip", value="yes",
                                        selection={"mode": "ids", "ids": ["01J..."]})
client.subscriber_operations.get(op["id"])

# Recurring notifications
r = client.recurrences.create(name="Weekly recap", title="Your week", all=True,
                              schedule={"frequency": "weekly", "time": "08:30", "weekdays": ["mon"]})
client.recurrences.pause(r["id"]); client.recurrences.resume(r["id"])
client.recurrences.update(r["id"], name="Recap"); client.recurrences.list(); client.recurrences.delete(r["id"])

# In-app messages and the Message Center inbox
client.in_app_messages.list(status="active")
client.in_app_messages.update("01J...", status="paused")
page = client.inbox.list(external_id="user-42", unread=True)   # page.raw["unread_count"]
client.inbox.update(page.data[0]["id"], read=True)

# Typed attributes
client.attributes.create(key="plan", type="string", description="Billing plan")
client.attributes.list()

# Events
client.events.record([{"name": "purchase", "external_id": "user-42", "value": 19.99}])

# Webhooks
wh = client.webhooks.create(url="https://example.com/pushee", events=["notification.sent"])
secret = wh["secret"]   # shown once
client.webhooks.update(wh["id"], enabled=False)
client.webhooks.rotate_secret(wh["id"], grace_period_hours=24)
client.webhooks.test(wh["id"])
client.webhooks.list(); client.webhooks.get(wh["id"]); client.webhooks.delete(wh["id"])

# OneSignal imports
imp = client.imports.create(platform="ios", app_identifier="com.acme.app", csv=open("export.csv").read())
client.imports.get(imp["id"])
csv_text = client.imports.errors(imp["id"])   # the error report as CSV text

# Key check
client.ping()   # {"project": "..."}
```

Extras: `client.journeys` (list/iterate, get, stats, enroll, exit), `client.sms` (create, get, messages,
iterate_messages, cancel, and `client.sms.subscribers`), `client.emails`, `client.email_contacts` and
`client.live_activities` (start, update, end, get, get_update) and `client.whatsapp` (send, get_message,
templates, and `client.whatsapp.subscribers`: list/iterate, create, get, delete, opt_out). For anything else use
`client.request("GET", "some/path", query=...)`.

## Errors

| Exception | When |
| --- | --- |
| `AuthenticationError` | 401 |
| `QuotaExceededError` | 402, `code` names the limit (`push_limit_reached`, ...) |
| `PermissionDeniedError` | 403 |
| `MissingScopeError` | 403 because the key lacks the operation's scope; subclass of `PermissionDeniedError`, `required_scope` names it (`notifications:write`, ...) |
| `NotFoundError` | 404 |
| `ConflictError` | 409, see `code` |
| `ValidationError` | 422, `errors` maps a field to its messages |
| `RateLimitError` | 429, `retry_after` in seconds |
| `ServerError` | 5xx |
| `APIError` | Any other non-2xx; base class of the above (`status`, `message`, `code`, `errors`, `body`, `headers`) |
| `APIConnectionError`, `APITimeoutError` | No HTTP answer |
| `WebhookSignatureError` | `construct_event` could not verify a webhook |

All derive from `PusheeError`.

```python
from pushee import ValidationError

try:
    client.notifications.create(title="Hi")
except ValidationError as e:
    print(e.errors)   # {"targeting": ["Exactly one of all (true), ..."]}
```

## Wrapped objects

SMS, WhatsApp, email, email contact and Live Activity endpoints answer `{"data": {...}}`; the SDK returns the object
itself (`client.sms.get(id)["status"]`). Code written for 1.0 that reads `result["data"]` keeps working with a
`DeprecationWarning`.

## Retries and idempotency

- `429` is retried after `Retry-After` (or exponential backoff), up to `max_retries`. A `Retry-After` above
  `max_retry_delay` (hourly limits) raises `RateLimitError` at once.
- `500`, `502`, `503`, `504` and network errors are retried only for requests that are safe to repeat: `GET`, `PUT`,
  `PATCH`, `DELETE`, or a request with an `Idempotency-Key`.
- `notifications.create`, `emails.create` and the Live Activity calls always send an `Idempotency-Key`: yours, or
  a random one per call, reused by its retries. A replay answers `200` with the original result, so a retry never
  sends twice. Pass your own key (an order id, for example) to make retries across processes safe too.
- `sms.create` and `whatsapp.send` have no idempotency on the server, so they send no key and are never retried
  after a `5xx` or a network error; check `sms.get` / `whatsapp.get_message` before sending again.

## Webhooks

```python
import os
from flask import Flask, request
import pushee

app = Flask(__name__)

@app.post("/pushee")
def pushee_webhook():
    try:
        event = pushee.construct_event(
            request.get_data(),                       # the raw body bytes
            request.headers.get("Pushee-Signature"),
            os.environ["PUSHEE_WEBHOOK_SECRET"],      # whsec_...
        )
    except pushee.WebhookSignatureError:
        return "", 400
    # Skip event["id"] if you have seen it, queue the work, answer 2xx.
    return "", 204
```

`pushee.verify(payload, header, secret, tolerance=300)` returns a bool instead. During a secret rotation the header
carries two signatures; either one is accepted. `pushee.sign(payload, secret, timestamp)` builds a header for tests.

## Identity hash

When the project requires identity verification, compute the hash on your server and give it to the app, which
passes it to the SDK's identity call:

```python
pushee.identity_hash("user-42", os.environ["PUSHEE_IDENTITY_SECRET"])
```

It is the lowercase hex HMAC-SHA256 of the external id, keyed with the identity secret.

## Development

```bash
python3 -m unittest discover -s tests -v
```

The tests use a local `http.server`; nothing else is needed.

## License

MIT
