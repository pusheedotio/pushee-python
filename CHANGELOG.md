# Changelog

## 1.3.0

- `media.upload()` uploads an image (bytes, a binary file or a base64 / `data:` URL string) and returns its
  `url` for any `image_url`.
- `notifications.retry_failed()` resends a finished notification to the devices whose delivery failed
  temporarily.
- Recurring notifications: `recurrences` (list, create, get, update, delete, pause, resume).
- In-app messages: `in_app_messages` (list/iterate, create, get, update, delete).
- Message Center: `inbox` (list/iterate, get, update, delete).
- Bulk device changes and exports: `subscriber_operations` (start, get).
- `users.merge()` and `users.get_consent()`.
- Typed attributes: `attributes` (list, create, get, update, delete).
- WhatsApp: `whatsapp.send()`, `whatsapp.get_message()`, `whatsapp.templates()` and `whatsapp.subscribers`
  (list/iterate, create, get, delete, opt_out). Like SMS, sends carry no idempotency key and are never retried
  after a 5xx or a network error.
- No dependency changes (standard library only).

## 1.2.0

- List results are a `ListResult` (a `list`) with a `truncated` attribute, so `segments.list()` tells when the list was cut off.

## 1.1.0

- SMS, email, email contact and Live Activity methods return the object itself instead of the
  `{"data": {...}}` envelope, like the Node and PHP SDKs. Backwards compatible: `result["data"]` and
  `result.get("data")` still return the object (with a `DeprecationWarning`) unless it has a `data`
  field of its own.
- `sms.create()` / `sms.send()` refuse an `idempotency_key` and are never retried after a 5xx or a
  network error: the API keeps no idempotency record for SMS sends, so a retry could deliver twice.
- `sms.messages()` / `sms.iterate_messages()` no longer take `limit` (fixed page size).
- `NotificationAction` has exactly `id` and `title`, the fields the API accepts.

## 1.0.0

- First release: `Pushee` client (stdlib only, Python 3.9+) with notifications (incl. A/B winner),
  templates, segments, subscribers, users and erasures, events, webhooks, imports and `ping`.
- Extras: journeys, SMS, emails, email contacts and Live Activities.
- Automatic retries (429 with `Retry-After`; 5xx and network errors for repeatable requests),
  automatic `Idempotency-Key` on notification, email and Live Activity creates.
- Cursor pages (`Page`) and generator-based auto-paging (`iterate` / `list_all`).
- Typed exceptions by status.
- Webhook signature verification (`verify`, `construct_event`, `sign`) and `identity_hash`.
