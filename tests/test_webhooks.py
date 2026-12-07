from __future__ import annotations

import hashlib
import hmac
import unittest

import pushee
from pushee import WebhookSignatureError, construct_event, identity_hash, sign, verify

TEST_VECTOR_SECRET = "whsec_KEEP_THIS_ON_YOUR_SERVER_0123456789abcdef"
T = 1767225600
BODY = (
    b'{"id":"01jg0000000000000000000000","type":"webhook.test","created_at":"2026-01-01T00:00:00.000Z",'
    b'"project_id":"01jf0000000000000000000000","data":{"webhook_id":"01jh0000000000000000000000",'
    b'"message":"This is a test event from Pushee."}}'
)
SIG = "d00ff153b34e21cbbf326fbeeced36a0c80ef97403314a7c3294daef5eebf7e1"
HEADER = "t=%d,v1=%s" % (T, SIG)


class WebhookVerificationTest(unittest.TestCase):
    def test_vector_passes(self) -> None:
        self.assertTrue(verify(BODY, HEADER, TEST_VECTOR_SECRET, now=T))
        self.assertTrue(verify(BODY.decode("utf-8"), HEADER, TEST_VECTOR_SECRET, now=T))  # str payload too

    def test_sign_reproduces_vector(self) -> None:
        self.assertEqual(sign(BODY, TEST_VECTOR_SECRET, T), HEADER)

    def test_tampered_body_fails(self) -> None:
        self.assertFalse(verify(BODY.replace(b"Pushee.", b"Pushee!"), HEADER, TEST_VECTOR_SECRET, now=T))

    def test_wrong_secret_fails(self) -> None:
        self.assertFalse(verify(BODY, HEADER, "whsec_wrong", now=T))

    def test_stale_timestamp_fails(self) -> None:
        self.assertFalse(verify(BODY, HEADER, TEST_VECTOR_SECRET, now=T + 301))
        self.assertFalse(verify(BODY, HEADER, TEST_VECTOR_SECRET, now=T - 301))
        self.assertTrue(verify(BODY, HEADER, TEST_VECTOR_SECRET, now=T + 300))
        self.assertTrue(verify(BODY, HEADER, TEST_VECTOR_SECRET, now=T + 1000, tolerance=1000))

    def test_missing_or_bad_timestamp_fails(self) -> None:
        self.assertFalse(verify(BODY, "v1=" + SIG, TEST_VECTOR_SECRET, now=T))
        self.assertFalse(verify(BODY, "t=abc,v1=" + SIG, TEST_VECTOR_SECRET, now=T))
        self.assertFalse(verify(BODY, "", TEST_VECTOR_SECRET, now=T))
        self.assertFalse(verify(BODY, None, TEST_VECTOR_SECRET, now=T))

    def test_rotation_with_two_signatures(self) -> None:
        old = "0" * 64
        self.assertTrue(verify(BODY, "t=%d,v1=%s,v1=%s" % (T, old, SIG), TEST_VECTOR_SECRET, now=T))
        self.assertTrue(verify(BODY, "t=%d,v1=%s,v1=%s" % (T, SIG, old), TEST_VECTOR_SECRET, now=T))
        self.assertTrue(verify(BODY, "t=%d, v1=%s, v0=ignored, x=1" % (T, SIG), TEST_VECTOR_SECRET, now=T))
        self.assertFalse(verify(BODY, "t=%d,v1=%s,v1=%s" % (T, old, old), TEST_VECTOR_SECRET, now=T))

    def test_construct_event(self) -> None:
        event = construct_event(BODY, HEADER, TEST_VECTOR_SECRET, now=T)
        self.assertEqual(event["type"], "webhook.test")
        self.assertEqual(event["data"]["message"], "This is a test event from Pushee.")
        with self.assertRaises(WebhookSignatureError):
            construct_event(BODY, HEADER, TEST_VECTOR_SECRET, now=T + 301)

    def test_construct_event_invalid_json(self) -> None:
        body = b"not json"
        with self.assertRaises(WebhookSignatureError):
            construct_event(body, sign(body, TEST_VECTOR_SECRET, T), TEST_VECTOR_SECRET, now=T)

    def test_namespace(self) -> None:
        self.assertTrue(pushee.Webhook.verify(BODY, HEADER, TEST_VECTOR_SECRET, now=T))


class IdentityHashTest(unittest.TestCase):
    def test_identity_hash(self) -> None:
        expected = hmac.new(b"secret", b"user-42", hashlib.sha256).hexdigest()
        self.assertEqual(identity_hash("user-42", "secret"), expected)
        self.assertEqual(len(expected), 64)
        self.assertEqual(expected, expected.lower())


if __name__ == "__main__":
    unittest.main()
