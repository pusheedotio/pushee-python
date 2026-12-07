from __future__ import annotations

import os
import unittest
from typing import Any, List
from unittest import mock

import pushee
from pushee import Pushee
from pushee._http import TransportResponse, build_query, encode_path, parse_retry_after

from mock_server import MockServer

KEY = "sk_test_secret_key"


class ServerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.server = MockServer().start()
        self.sleeps: List[float] = []
        self.client = Pushee(KEY, _base_url=self.server.url + "/api/v1", sleep=self.sleeps.append)

    def tearDown(self) -> None:
        self.server.stop()


class ClientBasicsTest(ServerTestCase):
    def test_headers_and_ping(self) -> None:
        self.server.enqueue(200, {"project": "01proj"})
        self.assertEqual(self.client.ping(), {"project": "01proj"})
        r = self.server.last
        self.assertEqual(r.method, "GET")
        self.assertEqual(r.path, "/api/v1/ping")
        self.assertEqual(r.headers["authorization"], "Bearer " + KEY)
        self.assertEqual(r.headers["accept"], "application/json")
        self.assertEqual(r.headers["user-agent"], "pushee-python/" + pushee.__version__)
        self.assertNotIn("content-type", r.headers)

    def test_json_body_sets_content_type(self) -> None:
        self.server.enqueue(201, {"id": "seg1"})
        self.client.segments.create(name="VIP", definition={"match": "all", "rules": []})
        r = self.server.last
        self.assertEqual(r.headers["content-type"], "application/json")
        self.assertEqual(r.json(), {"name": "VIP", "definition": {"match": "all", "rules": []}})

    def test_params_dict_and_kwargs_merge_with_unknown_keys(self) -> None:
        self.server.enqueue(202, {"id": "n1"})
        self.client.notifications.create({"title": "Hi", "all": True}, future_field={"x": 1})
        self.assertEqual(self.server.last.json(), {"title": "Hi", "all": True, "future_field": {"x": 1}})

    def test_talks_to_pushee_io(self) -> None:
        calls = []

        def transport(method: str, url: str, headers: Any, body: Any, timeout: float) -> TransportResponse:
            calls.append(url)
            return TransportResponse(200, {"content-type": "application/json"}, b'{"project":"p"}')

        Pushee(KEY, transport=transport).ping()
        self.assertEqual(calls, ["https://pushee.io/api/v1/ping"])

    def test_env_fallbacks(self) -> None:
        with mock.patch.dict(os.environ, {"PUSHEE_API_KEY": "sk_env"}):
            Pushee()
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(pushee.PusheeError):
                Pushee()

    def test_key_never_in_repr(self) -> None:
        self.assertNotIn(KEY, repr(self.client))
        self.assertNotIn(KEY, repr(self.client._http))

    def test_path_encoding(self) -> None:
        self.assertEqual(encode_path("user/42"), "user%2F42")
        self.assertEqual(encode_path("a b+c?"), "a%20b%2Bc%3F")
        self.server.enqueue(200, {"external_id": "user/42"})
        self.client.users.get("user/42")
        self.assertEqual(self.server.last.raw_path, "/api/v1/users/user%2F42")

    def test_query_building(self) -> None:
        self.assertEqual(build_query({"a": None, "b": True, "c": False, "d": 5}), "b=true&c=false&d=5")
        self.server.enqueue(200, {"data": [], "next_cursor": None})
        self.client.subscribers.list(limit=10, identity_verified=True, platform=None, tag="plan:pro")
        r = self.server.last
        self.assertEqual(r.query, {"limit": "10", "identity_verified": "true", "tag": "plan:pro"})

    def test_204_returns_none(self) -> None:
        self.server.enqueue(204)
        self.assertIsNone(self.client.webhooks.delete("wh1"))
        self.assertEqual(self.server.last.method, "DELETE")


class ErrorMappingTest(ServerTestCase):
    def _raises(self, status: int, body: Any, cls: type, headers: Any = None) -> Any:
        self.server.enqueue(status, body, headers=headers)
        with self.assertRaises(cls) as ctx:
            self.client.segments.get("x")
        return ctx.exception

    def test_401(self) -> None:
        e = self._raises(401, {"message": "Unauthenticated."}, pushee.AuthenticationError)
        self.assertEqual(e.status, 401)
        self.assertEqual(str(e), "Unauthenticated.")
        self.assertNotIn(KEY, str(e) + repr(e))

    def test_402_with_code(self) -> None:
        e = self._raises(402, {"message": "Push limit reached.", "code": "push_limit_reached"},
                         pushee.QuotaExceededError)
        self.assertEqual(e.code, "push_limit_reached")

    def test_403_404_409(self) -> None:
        self._raises(403, {"message": "Forbidden"}, pushee.PermissionDeniedError)
        e = self._raises(404, {"message": "Not found."}, pushee.NotFoundError)
        self.assertIsInstance(e, pushee.APIError)
        e = self._raises(409, {"message": "Busy", "code": "busy"}, pushee.ConflictError)
        self.assertEqual(e.code, "busy")

    def test_403_missing_scope(self) -> None:
        e = self._raises(403, {"message": "This API key lacks the notifications:write scope.",
                               "required_scope": "notifications:write"}, pushee.MissingScopeError)
        self.assertIsInstance(e, pushee.PermissionDeniedError)
        self.assertEqual(e.required_scope, "notifications:write")
        self.assertEqual(e.status, 403)
        self.assertEqual(str(e), "This API key lacks the notifications:write scope.")
        e = self._raises(403, {"message": "Forbidden"}, pushee.PermissionDeniedError)
        self.assertNotIsInstance(e, pushee.MissingScopeError)

    def test_422_errors(self) -> None:
        e = self._raises(422, {"message": "The name field is required.",
                               "errors": {"name": ["The name field is required."]}}, pushee.ValidationError)
        self.assertEqual(e.errors, {"name": ["The name field is required."]})
        self.assertEqual(e.body["message"], "The name field is required.")

    def test_non_json_error_message(self) -> None:
        self.server.enqueue(413, body="<html>too large</html>", headers={"Content-Type": "text/html"})
        with self.assertRaises(pushee.APIError) as ctx:
            self.client.segments.get("x")
        self.assertIs(type(ctx.exception), pushee.APIError)
        self.assertEqual(str(ctx.exception), "HTTP 413")

    def test_500_is_server_error(self) -> None:
        client = Pushee(KEY, _base_url=self.server.url + "/api/v1", max_retries=0)
        self.server.enqueue(500, {"message": "Server Error"})
        with self.assertRaises(pushee.ServerError):
            client.segments.get("x")

    def test_connection_error(self) -> None:
        client = Pushee(KEY, _base_url="http://127.0.0.1:1", max_retries=1, sleep=self.sleeps.append)
        with self.assertRaises(pushee.APIConnectionError):
            client.ping()
        self.assertEqual(len(self.sleeps), 1)  # GET retried once

    def test_timeout_error(self) -> None:
        import socket
        import urllib.request

        with mock.patch.object(urllib.request, "urlopen", side_effect=socket.timeout("timed out")):
            client = Pushee(KEY, _base_url=self.server.url + "/api/v1", max_retries=0)
            with self.assertRaises(pushee.APITimeoutError):
                client.ping()


class RetryTest(ServerTestCase):
    def test_429_retries_honouring_retry_after(self) -> None:
        self.server.enqueue(429, {"message": "Too Many Attempts."}, headers={"Retry-After": "7"})
        self.server.enqueue(201, {"id": "seg"})
        self.assertEqual(self.client.segments.create(name="x", definition={}), {"id": "seg"})
        self.assertEqual(self.sleeps, [7.0])
        self.assertEqual(len(self.server.requests), 2)

    def test_429_gives_up_after_max_retries(self) -> None:
        for _ in range(3):
            self.server.enqueue(429, {"message": "Too Many Attempts."}, headers={"Retry-After": "1"})
        with self.assertRaises(pushee.RateLimitError) as ctx:
            self.client.ping()
        self.assertEqual(ctx.exception.retry_after, 1.0)
        self.assertEqual(len(self.server.requests), 3)

    def test_retry_after_above_max_delay_raises_at_once(self) -> None:
        self.server.enqueue(429, {"message": "Too Many Attempts."}, headers={"Retry-After": "3600"})
        with self.assertRaises(pushee.RateLimitError) as ctx:
            self.client.imports.create(platform="ios", app_identifier="a", csv="x")
        self.assertEqual(ctx.exception.retry_after, 3600.0)
        self.assertEqual(self.sleeps, [])
        self.assertEqual(len(self.server.requests), 1)

    def test_retry_on_503_for_get(self) -> None:
        self.server.enqueue(503, {"message": "Down"})
        self.server.enqueue(200, {"id": "n1"})
        self.assertEqual(self.client.notifications.get("n1"), {"id": "n1"})
        self.assertEqual(len(self.sleeps), 1)
        self.assertGreater(self.sleeps[0], 0)
        self.assertLessEqual(self.sleeps[0], 0.625)

    def test_no_retry_on_503_for_post_without_key(self) -> None:
        self.server.enqueue(503, {"message": "Down"})
        with self.assertRaises(pushee.ServerError):
            self.client.segments.create(name="x", definition={})
        self.assertEqual(len(self.server.requests), 1)
        self.assertEqual(self.sleeps, [])

    def test_notification_create_retries_with_same_auto_key(self) -> None:
        self.server.enqueue(503, {"message": "Down"})
        self.server.enqueue(502, {"message": "Down"})
        self.server.enqueue(202, {"id": "n1"})
        self.assertEqual(self.client.notifications.create(title="Hi", all=True), {"id": "n1"})
        keys = [r.headers.get("idempotency-key") for r in self.server.requests]
        self.assertEqual(len(keys), 3)
        self.assertTrue(keys[0])
        self.assertEqual(len(set(keys)), 1)

    def test_explicit_idempotency_key(self) -> None:
        self.server.enqueue(200, {"id": "n1"}, headers={"Idempotent-Replayed": "true"})
        self.client.notifications.create({"title": "Hi", "all": True}, idempotency_key="order-1042")
        self.assertEqual(self.server.last.headers["idempotency-key"], "order-1042")

    def test_auto_keys_differ_between_calls(self) -> None:
        self.server.enqueue(202, {})
        self.server.enqueue(202, {})
        self.client.notifications.create(title="a", all=True)
        self.client.notifications.create(title="b", all=True)
        a, b = (r.headers["idempotency-key"] for r in self.server.requests)
        self.assertNotEqual(a, b)

    def test_parse_retry_after_http_date(self) -> None:
        self.assertEqual(parse_retry_after("Thu, 01 Jan 2026 00:00:10 GMT", now=lambda: 1767225600.0), 10.0)
        self.assertEqual(parse_retry_after("2.5"), 2.5)
        self.assertIsNone(parse_retry_after("soon"))
        self.assertIsNone(parse_retry_after(None))

    def test_custom_transport(self) -> None:
        calls = []

        def transport(method: str, url: str, headers: Any, body: Any, timeout: float) -> TransportResponse:
            calls.append((method, url, timeout))
            return TransportResponse(200, {"content-type": "application/json"}, b'{"project":"p"}')

        client = Pushee(KEY, transport=transport, timeout=5)
        self.assertEqual(client.ping(), {"project": "p"})
        self.assertEqual(calls, [("GET", "https://pushee.io/api/v1/ping", 5)])


if __name__ == "__main__":
    unittest.main()
