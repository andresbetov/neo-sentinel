"""Unit tests for NasaNeoWsClient retries, 429 backoff, and error diagnostics."""

from __future__ import annotations

import io
import json
import unittest
import urllib.error
from email.message import Message
from typing import Any

from neo_sentinel.nasa_client import NasaApiError, NasaNeoWsClient
from tests.fixtures import sample_neows_feed


class _FakeResponse:
    def __init__(self, payload: dict[str, Any], status: int = 200) -> None:
        self._body = json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


class TestNasaNeoWsClient(unittest.TestCase):
    def test_retries_on_429_and_succeeds(self) -> None:
        attempts = 0
        sleeps: list[float] = []

        def fake_urlopen(request: Any, timeout: float = 0) -> _FakeResponse:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                headers = Message()
                headers["Retry-After"] = "3"
                raise urllib.error.HTTPError(
                    url=request.full_url,
                    code=429,
                    msg="Too Many Requests",
                    hdrs=headers,
                    fp=io.BytesIO(b'{"error":"OVER_RATE_LIMIT"}'),
                )
            return _FakeResponse(sample_neows_feed("2026-12-28"))

        client = NasaNeoWsClient(
            api_key="DEMO_KEY",
            max_retries=2,
            backoff_base=1.0,
            urlopen_fn=fake_urlopen,
            sleep_fn=sleeps.append,
        )
        payload = client.fetch_feed("2026-12-28")
        self.assertEqual(attempts, 2)
        self.assertEqual(sleeps, [3.0])
        self.assertEqual(payload["element_count"], 3)

    def test_raises_clear_demo_key_hint_after_exhausted_429(self) -> None:
        sleeps: list[float] = []

        def always_429(request: Any, timeout: float = 0) -> None:
            raise urllib.error.HTTPError(
                url=request.full_url,
                code=429,
                msg="Too Many Requests",
                hdrs=Message(),
                fp=io.BytesIO(b"rate limit exceeded"),
            )

        client = NasaNeoWsClient(
            api_key="DEMO_KEY",
            max_retries=2,
            backoff_base=0.5,
            urlopen_fn=always_429,
            sleep_fn=sleeps.append,
        )
        with self.assertRaises(NasaApiError) as ctx:
            client.fetch_feed("2026-12-28")

        self.assertEqual(ctx.exception.status_code, 429)
        self.assertTrue(ctx.exception.is_rate_limit)
        self.assertIn("NASA_API_KEY", str(ctx.exception))
        self.assertEqual(sleeps, [0.5, 1.0])


if __name__ == "__main__":
    unittest.main()
