from __future__ import annotations

import unittest
from typing import Any, Callable, List

import pushee
from pushee import Page, Pushee

from mock_server import MockServer


class ResourceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.server = MockServer().start()
        self.client = Pushee("sk_test", _base_url=self.server.url + "/api/v1", sleep=lambda s: None)

    def tearDown(self) -> None:
        self.server.stop()

    def test_method_and_path_table(self) -> None:
        c = self.client
        # (call, method, raw path, expected json body or None)
        cases: List[Any] = [
            (lambda: c.notifications.create(title="T", all=True), "POST", "/api/v1/notifications",
             {"title": "T", "all": True}),
            (lambda: c.notifications.get("n1"), "GET", "/api/v1/notifications/n1", None),
            (lambda: c.notifications.cancel("n1"), "POST", "/api/v1/notifications/n1/cancel", None),
            (lambda: c.notifications.pick_winner("n1", "B"), "POST", "/api/v1/notifications/n1/ab-test/winner",
             {"variant": "B"}),
            (lambda: c.notifications.pick_winner("n1"), "POST", "/api/v1/notifications/n1/ab-test/winner", {}),
            (lambda: c.templates.list(), "GET", "/api/v1/templates", None),
            (lambda: c.templates.create(name="x", title="t"), "POST", "/api/v1/templates", {"name": "x", "title": "t"}),
            (lambda: c.templates.get("t1"), "GET", "/api/v1/templates/t1", None),
            (lambda: c.templates.update("t1", body=None), "PATCH", "/api/v1/templates/t1", {"body": None}),
            (lambda: c.templates.delete("t1"), "DELETE", "/api/v1/templates/t1", None),
            (lambda: c.segments.list(), "GET", "/api/v1/segments", None),
            (lambda: c.segments.get("s1"), "GET", "/api/v1/segments/s1", None),
            (lambda: c.segments.update("s1", {"name": "y"}), "PATCH", "/api/v1/segments/s1", {"name": "y"}),
            (lambda: c.segments.delete("s1"), "DELETE", "/api/v1/segments/s1", None),
            (lambda: c.subscribers.get("sub1"), "GET", "/api/v1/subscribers/sub1", None),
            (lambda: c.subscribers.delete("sub1"), "DELETE", "/api/v1/subscribers/sub1", None),
            (lambda: c.subscribers.update_tags("sub1", {"plan": "pro", "old": None}), "PUT",
             "/api/v1/subscribers/sub1/tags", {"tags": {"plan": "pro", "old": None}}),
            (lambda: c.subscribers.set_external_id("sub1", None), "PUT", "/api/v1/subscribers/sub1/external-id",
             {"external_id": None}),
            (lambda: c.subscribers.lookup(["user-42"], verified_only=True), "POST", "/api/v1/subscribers/lookup",
             {"external_ids": ["user-42"], "verified_only": True}),
            (lambda: c.subscribers.lookup(["user-42"]), "POST", "/api/v1/subscribers/lookup",
             {"external_ids": ["user-42"]}),
            (lambda: c.users.get("user/42"), "GET", "/api/v1/users/user%2F42", None),
            (lambda: c.users.update_aliases("u1", {"crm": "c-1"}), "PUT", "/api/v1/users/u1/aliases",
             {"aliases": {"crm": "c-1"}}),
            (lambda: c.users.export("u1"), "GET", "/api/v1/users/u1/export", None),
            (lambda: c.users.erase("u1"), "DELETE", "/api/v1/users/u1", None),
            (lambda: c.users.get_erasure("e1"), "GET", "/api/v1/erasures/e1", None),
            (lambda: c.events.record([{"name": "purchase", "external_id": "u1", "value": 9.5}]), "POST",
             "/api/v1/events", {"events": [{"name": "purchase", "external_id": "u1", "value": 9.5}]}),
            (lambda: c.webhooks.list(), "GET", "/api/v1/webhooks", None),
            (lambda: c.webhooks.create(url="https://a.example.com/h", events=["notification.sent"]), "POST",
             "/api/v1/webhooks", {"url": "https://a.example.com/h", "events": ["notification.sent"]}),
            (lambda: c.webhooks.get("w1"), "GET", "/api/v1/webhooks/w1", None),
            (lambda: c.webhooks.update("w1", enabled=False), "PATCH", "/api/v1/webhooks/w1", {"enabled": False}),
            (lambda: c.webhooks.rotate_secret("w1", 0), "POST", "/api/v1/webhooks/w1/rotate-secret",
             {"grace_period_hours": 0}),
            (lambda: c.webhooks.test("w1"), "POST", "/api/v1/webhooks/w1/test", None),
            (lambda: c.imports.create(platform="ios", app_identifier="com.acme", csv="a,b"), "POST",
             "/api/v1/imports", {"platform": "ios", "app_identifier": "com.acme", "csv": "a,b"}),
            (lambda: c.imports.get("i1"), "GET", "/api/v1/imports/i1", None),
            (lambda: c.ping(), "GET", "/api/v1/ping", None),
            # Extras
            (lambda: c.journeys.get("j1"), "GET", "/api/v1/journeys/j1", None),
            (lambda: c.journeys.stats("j1"), "GET", "/api/v1/journeys/j1/stats", None),
            (lambda: c.journeys.enroll("j1", external_id="u1"), "POST", "/api/v1/journeys/j1/enroll",
             {"external_id": "u1"}),
            (lambda: c.journeys.exit("j1", subscriber_id="s1"), "POST", "/api/v1/journeys/j1/exit",
             {"subscriber_id": "s1"}),
            (lambda: c.sms.create(to={"phone": "+4915112345678"}, body="Hi"), "POST", "/api/v1/sms",
             {"to": {"phone": "+4915112345678"}, "body": "Hi"}),
            (lambda: c.sms.get("m1"), "GET", "/api/v1/sms/m1", None),
            (lambda: c.sms.cancel("m1"), "POST", "/api/v1/sms/m1/cancel", None),
            (lambda: c.sms.subscribers.create(phone="+4915112345678"), "POST", "/api/v1/sms/subscribers",
             {"phone": "+4915112345678"}),
            (lambda: c.sms.subscribers.update("ss1", status="unsubscribed"), "PATCH", "/api/v1/sms/subscribers/ss1",
             {"status": "unsubscribed"}),
            (lambda: c.emails.create(subject="Hi"), "POST", "/api/v1/emails", {"subject": "Hi"}),
            (lambda: c.emails.cancel("em1"), "POST", "/api/v1/emails/em1/cancel", None),
            (lambda: c.email_contacts.delete("ec1"), "DELETE", "/api/v1/email-contacts/ec1", None),
            (lambda: c.live_activities.start("delivery", content_state={"eta": 5}), "POST",
             "/api/v1/live-activities/delivery/start", {"content_state": {"eta": 5}}),
            (lambda: c.live_activities.end("la1"), "POST", "/api/v1/live-activities/la1/end", {}),
            (lambda: c.live_activities.get_update("u1"), "GET", "/api/v1/live-activity-updates/u1", None),
            # 1.3
            (lambda: c.notifications.retry_failed("n1"), "POST", "/api/v1/notifications/n1/retry-failed", None),
            (lambda: c.media.upload(b"\x89PNG"), "POST", "/api/v1/media", {"data": "iVBORw=="}),
            (lambda: c.media.upload("data:image/png;base64,iVBORw=="), "POST", "/api/v1/media",
             {"data": "data:image/png;base64,iVBORw=="}),
            (lambda: c.recurrences.list(), "GET", "/api/v1/recurrences", None),
            (lambda: c.recurrences.create(name="Recap", title="T"), "POST", "/api/v1/recurrences",
             {"name": "Recap", "title": "T"}),
            (lambda: c.recurrences.get("r1"), "GET", "/api/v1/recurrences/r1", None),
            (lambda: c.recurrences.update("r1", name="R"), "PATCH", "/api/v1/recurrences/r1", {"name": "R"}),
            (lambda: c.recurrences.delete("r1"), "DELETE", "/api/v1/recurrences/r1", None),
            (lambda: c.recurrences.pause("r1"), "POST", "/api/v1/recurrences/r1/pause", None),
            (lambda: c.recurrences.resume("r1"), "POST", "/api/v1/recurrences/r1/resume", None),
            (lambda: c.in_app_messages.create(name="Welcome"), "POST", "/api/v1/in-app-messages", {"name": "Welcome"}),
            (lambda: c.in_app_messages.get("m1"), "GET", "/api/v1/in-app-messages/m1", None),
            (lambda: c.in_app_messages.update("m1", status="paused"), "PATCH", "/api/v1/in-app-messages/m1",
             {"status": "paused"}),
            (lambda: c.in_app_messages.delete("m1"), "DELETE", "/api/v1/in-app-messages/m1", None),
            (lambda: c.inbox.get("i1"), "GET", "/api/v1/inbox/i1", None),
            (lambda: c.inbox.update("i1", read=True), "PATCH", "/api/v1/inbox/i1", {"read": True}),
            (lambda: c.inbox.delete("i1"), "DELETE", "/api/v1/inbox/i1", None),
            (lambda: c.subscriber_operations.start(type="untag", key="vip", selection={"mode": "ids", "ids": ["s1"]}),
             "POST", "/api/v1/subscriber-operations",
             {"type": "untag", "key": "vip", "selection": {"mode": "ids", "ids": ["s1"]}}),
            (lambda: c.subscriber_operations.get("op1"), "GET", "/api/v1/subscriber-operations/op1", None),
            (lambda: c.users.merge("user/1", "user-2"), "POST", "/api/v1/users/user%2F1/merge", {"into": "user-2"}),
            (lambda: c.users.get_consent("user/1"), "GET", "/api/v1/users/user%2F1/consent", None),
            (lambda: c.attributes.list(), "GET", "/api/v1/attributes", None),
            (lambda: c.attributes.create(key="plan", type="string"), "POST", "/api/v1/attributes",
             {"key": "plan", "type": "string"}),
            (lambda: c.attributes.get("a1"), "GET", "/api/v1/attributes/a1", None),
            (lambda: c.attributes.update("a1", description="d"), "PATCH", "/api/v1/attributes/a1", {"description": "d"}),
            (lambda: c.attributes.delete("a1"), "DELETE", "/api/v1/attributes/a1", None),
            (lambda: c.whatsapp.send(to="+4915112345678", text="Hi"), "POST", "/api/v1/whatsapp/messages",
             {"to": "+4915112345678", "text": "Hi"}),
            (lambda: c.whatsapp.get_message("w1"), "GET", "/api/v1/whatsapp/messages/w1", None),
            (lambda: c.whatsapp.templates(), "GET", "/api/v1/whatsapp/templates", None),
            (lambda: c.whatsapp.subscribers.create(phone="+4915112345678", opt_in=True), "POST",
             "/api/v1/whatsapp/subscribers", {"phone": "+4915112345678", "opt_in": True}),
            (lambda: c.whatsapp.subscribers.get("ws1"), "GET", "/api/v1/whatsapp/subscribers/ws1", None),
            (lambda: c.whatsapp.subscribers.delete("ws1"), "DELETE", "/api/v1/whatsapp/subscribers/ws1", None),
            (lambda: c.whatsapp.subscribers.opt_out("ws1"), "POST", "/api/v1/whatsapp/subscribers/ws1/opt-out", None),
        ]
        for call, method, path, body in cases:
            with self.subTest(method=method, path=path):
                self.server.enqueue(200, {"data": [], "ok": True})
                call()
                r = self.server.last
                self.assertEqual(r.method, method)
                self.assertEqual(r.raw_path, path)
                self.assertEqual(r.json(), body)

    def test_non_cursor_lists_return_data(self) -> None:
        self.server.enqueue(200, {"data": [{"id": "s1"}, {"id": "s2"}], "truncated": False})
        self.assertEqual(self.client.segments.list(), [{"id": "s1"}, {"id": "s2"}])

    def test_segment_list_exposes_truncated(self) -> None:
        self.server.enqueue(200, {"data": [{"id": "s1"}], "truncated": True})
        segments = self.client.segments.list()
        self.assertTrue(segments.truncated)
        self.assertEqual(segments, [{"id": "s1"}])

    def test_list_returns_page(self) -> None:
        self.server.enqueue(200, {"data": [{"id": "n2"}, {"id": "n1"}], "next_cursor": "n1"})
        page = self.client.notifications.list(status="sent", limit=2)
        self.assertIsInstance(page, Page)
        self.assertEqual([n["id"] for n in page], ["n2", "n1"])
        self.assertEqual(page.next_cursor, "n1")
        self.assertTrue(page.has_more)
        self.assertEqual(self.server.last.query, {"status": "sent", "limit": "2"})

    def test_iterate_walks_every_page(self) -> None:
        self.server.enqueue(200, {"data": [{"id": "3"}, {"id": "2"}], "next_cursor": "2"})
        self.server.enqueue(200, {"data": [{"id": "1"}], "next_cursor": "1"})
        self.server.enqueue(200, {"data": [], "next_cursor": None})
        ids = [n["id"] for n in self.client.notifications.iterate(status="sent", limit=2)]
        self.assertEqual(ids, ["3", "2", "1"])
        queries = [r.query for r in self.server.requests]
        self.assertEqual(queries, [
            {"status": "sent", "limit": "2"},
            {"status": "sent", "limit": "2", "cursor": "2"},
            {"status": "sent", "limit": "2", "cursor": "1"},
        ])

    def test_iterate_is_lazy_and_list_all_alias(self) -> None:
        gen = self.client.subscribers.list_all(external_id="u1")
        self.assertEqual(self.server.requests, [])
        self.server.enqueue(200, {"data": [{"id": "a"}], "next_cursor": None})
        self.assertEqual(list(gen), [{"id": "a"}])
        self.assertEqual(self.server.last.query, {"external_id": "u1"})

    def test_sms_messages_iterate(self) -> None:
        self.server.enqueue(200, {"data": [{"id": "1"}], "next_cursor": "1"})
        self.server.enqueue(200, {"data": [{"id": "0"}], "next_cursor": None})
        ids = [m["id"] for m in self.client.sms.iterate_messages("sms1", status="failed")]
        self.assertEqual(ids, ["1", "0"])
        self.assertEqual(self.server.last.path, "/api/v1/sms/sms1/messages")

    def test_imports_errors_returns_csv(self) -> None:
        csv = "row,onesignal_id,reason,message\n4,9b2f-0003,missing_token,\"No token.\"\n"
        self.server.enqueue(200, body=csv, headers={"Content-Type": "text/csv; charset=UTF-8"})
        self.assertEqual(self.client.imports.errors("i1"), csv)
        self.assertEqual(self.server.last.path, "/api/v1/imports/i1/errors")

    def test_emails_and_live_activities_send_idempotency_keys(self) -> None:
        calls: List[Callable[[], Any]] = [
            lambda: self.client.emails.create(subject="x"),
            lambda: self.client.live_activities.update("la1", event="update"),
        ]
        for call in calls:
            self.server.enqueue(202, {})
            call()
            self.assertTrue(self.server.last.headers.get("idempotency-key"))

    def test_sms_create_is_not_retried_and_sends_no_idempotency_key(self) -> None:
        # The server ignores Idempotency-Key on POST /sms: a retried send would deliver twice.
        self.server.enqueue(503, {"message": "Unavailable"})
        with self.assertRaises(pushee.APIError):
            self.client.sms.create(to={"phone": "+4915112345678"}, body="Hi")
        self.assertEqual(len(self.server.requests), 1)
        self.assertIsNone(self.server.last.headers.get("idempotency-key"))
        with self.assertRaises(TypeError):
            self.client.sms.create(body="Hi", idempotency_key="k")  # type: ignore[call-arg]

    def test_whatsapp_send_is_not_retried_and_sends_no_idempotency_key(self) -> None:
        self.server.enqueue(503, {"message": "Unavailable"})
        with self.assertRaises(pushee.APIError):
            self.client.whatsapp.send(to="+4915112345678", text="Hi")
        self.assertEqual(len(self.server.requests), 1)
        self.assertIsNone(self.server.last.headers.get("idempotency-key"))
        with self.assertRaises(TypeError):
            self.client.whatsapp.send(text="Hi", idempotency_key="k")  # type: ignore[call-arg]

    def test_media_upload_reads_file_objects_and_does_not_retry_a_422(self) -> None:
        import io

        self.server.enqueue(201, {"url": "https://pushee.io/media/p/x.png"})
        result = self.client.media.upload(io.BytesIO(b"GIF89a"))
        self.assertEqual(result["url"], "https://pushee.io/media/p/x.png")
        self.assertEqual(self.server.last.json(), {"data": "R0lGODlh"})
        self.server.enqueue(422, {"message": "Invalid", "errors": {"data": ["Not an image."]}})
        with self.assertRaises(pushee.ValidationError):
            self.client.media.upload(b"nope")
        self.assertEqual(len(self.server.requests), 2)
        with self.assertRaises(TypeError):
            self.client.media.upload(42)

    def test_inbox_and_whatsapp_subscribers_are_cursor_lists(self) -> None:
        self.server.enqueue(200, {"data": [{"id": "i2"}], "next_cursor": "i2", "unread_count": 3})
        page = self.client.inbox.list(external_id="u1", unread=True, limit=1)
        self.assertEqual(page.raw["unread_count"], 3)
        self.assertEqual(self.server.last.query, {"external_id": "u1", "unread": "true", "limit": "1"})
        self.server.enqueue(200, {"data": [{"id": "w1"}], "next_cursor": None})
        self.assertEqual(list(self.client.whatsapp.subscribers.iterate(status="subscribed")), [{"id": "w1"}])
        self.assertEqual(self.server.last.path, "/api/v1/whatsapp/subscribers")

    def test_notification_action_type_has_only_the_fields_the_api_accepts(self) -> None:
        from pushee.types import NotificationAction

        self.assertEqual(set(NotificationAction.__annotations__), {"id", "title"})
        self.assertEqual(NotificationAction.__required_keys__, frozenset({"id", "title"}))

    def test_wrapped_objects_are_unwrapped_and_the_old_envelope_access_still_works(self) -> None:
        calls: List[Callable[[], Any]] = [
            lambda: self.client.sms.create(to={"all": True}, body="Hi"),
            lambda: self.client.sms.get("m1"),
            lambda: self.client.sms.cancel("m1"),
            lambda: self.client.sms.subscribers.get("ss1"),
            lambda: self.client.emails.get("e1"),
            lambda: self.client.email_contacts.update("c1", status="unsubscribed"),
            lambda: self.client.live_activities.get("la1"),
            lambda: self.client.live_activities.end("la1"),
            lambda: self.client.whatsapp.get_message("w1"),
            lambda: self.client.whatsapp.subscribers.opt_out("ws1"),
        ]
        for call in calls:
            self.server.enqueue(200, {"data": {"id": "x1", "status": "queued"}})
            result = call()
            self.assertEqual(result["id"], "x1")
            self.assertEqual(result, {"id": "x1", "status": "queued"})
            with self.assertWarns(DeprecationWarning):
                self.assertEqual(result["data"]["id"], "x1")
            with self.assertWarns(DeprecationWarning):
                self.assertEqual(result.get("data")["id"], "x1")
            self.assertIsNone(result.get("missing"))

    def test_an_object_with_its_own_data_field_keeps_it(self) -> None:
        self.server.enqueue(200, {"data": {"id": "la1", "data": {"eta": 5}}})
        self.assertEqual(self.client.live_activities.get("la1")["data"], {"eta": 5})


if __name__ == "__main__":
    unittest.main()
