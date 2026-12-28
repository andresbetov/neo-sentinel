"""Resilient HTTP client for NASA NeoWs (Near-Earth Object Web Service)."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from neo_sentinel.config import (
    DEFAULT_API_KEY,
    DEFAULT_BACKOFF_BASE_SECONDS,
    DEFAULT_MAX_RETRIES,
    DEFAULT_TIMEOUT_SECONDS,
    NASA_NEOWS_FEED_URL,
    USER_AGENT,
)
from neo_sentinel.models import AsteroidObservation

_RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})


class NasaApiError(RuntimeError):
    """Raised when the NASA NeoWs API returns a non-recoverable error."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        is_rate_limit: bool = False,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.is_rate_limit = is_rate_limit
        self.retry_after = retry_after


def _parse_retry_after(header_value: str | None) -> float | None:
    if not header_value:
        return None
    try:
        seconds = float(header_value.strip())
        return max(0.0, min(seconds, 60.0))
    except ValueError:
        return None


class NasaNeoWsClient:
    """HTTP client for NASA NeoWs /feed with timeout and exponential backoff."""

    def __init__(
        self,
        api_key: str = DEFAULT_API_KEY,
        *,
        base_url: str = NASA_NEOWS_FEED_URL,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_base: float = DEFAULT_BACKOFF_BASE_SECONDS,
        urlopen_fn: Callable[..., Any] | None = None,
        sleep_fn: Callable[[float], None] | None = None,
    ) -> None:
        self.api_key = api_key.strip() if api_key else DEFAULT_API_KEY
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self._urlopen = urlopen_fn or urllib.request.urlopen
        self._sleep = sleep_fn or time.sleep

    def build_feed_url(self, target_date: str) -> str:
        """Build the NASA NeoWs /feed URL for a single UTC date."""
        query = urllib.parse.urlencode(
            {
                "start_date": target_date,
                "end_date": target_date,
                "api_key": self.api_key,
            }
        )
        return f"{self.base_url}?{query}"

    def fetch_feed(self, target_date: str) -> dict[str, Any]:
        """Fetch raw JSON payload from NASA NeoWs /feed for target_date (YYYY-MM-DD)."""
        url = self.build_feed_url(target_date)
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            },
            method="GET",
        )

        last_error: NasaApiError | None = None
        for attempt in range(self.max_retries + 1):
            try:
                with self._urlopen(request, timeout=self.timeout) as response:
                    raw_bytes = response.read()
                    status = getattr(response, "status", 200)
                    if status >= 400:
                        raise NasaApiError(
                            f"Unexpected HTTP {status} from NASA NeoWs API.",
                            status_code=status,
                        )
                    payload = json.loads(raw_bytes.decode("utf-8"))
                    if not isinstance(payload, dict):
                        raise NasaApiError(
                            "NASA NeoWs API returned a non-object JSON payload."
                        )
                    return payload
            except urllib.error.HTTPError as exc:
                status = exc.code
                retry_after = _parse_retry_after(
                    exc.headers.get("Retry-After") if exc.headers else None
                )
                body_snippet = ""
                try:
                    body_snippet = exc.read().decode("utf-8", errors="replace")[:300]
                except Exception:
                    body_snippet = ""

                is_rate_limit = status == 429
                hint = ""
                if is_rate_limit and self.api_key == DEFAULT_API_KEY:
                    hint = (
                        " You are using DEMO_KEY, which has strict shared IP rate "
                        "limits on GitHub Actions runners. Register a free personal "
                        "key at https://api.nasa.gov/ and save it as the NASA_API_KEY "
                        "repository secret."
                    )

                last_error = NasaApiError(
                    f"NASA NeoWs API HTTP {status}: {body_snippet or exc.reason}.{hint}",
                    status_code=status,
                    is_rate_limit=is_rate_limit,
                    retry_after=retry_after,
                )

                if status in _RETRYABLE_STATUS_CODES and attempt < self.max_retries:
                    delay = (
                        retry_after
                        if retry_after is not None
                        else self.backoff_base * (2**attempt)
                    )
                    self._sleep(delay)
                    continue
                raise last_error from exc
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = NasaApiError(
                    f"Network error contacting NASA NeoWs API: {exc}"
                )
                if attempt < self.max_retries:
                    self._sleep(self.backoff_base * (2**attempt))
                    continue
                raise last_error from exc
            except json.JSONDecodeError as exc:
                raise NasaApiError(
                    f"Malformed JSON response from NASA NeoWs API: {exc}"
                ) from exc

        assert last_error is not None
        raise last_error


def parse_feed_observations(
    payload: dict[str, Any],
    target_date: str,
) -> list[AsteroidObservation]:
    """Extract, validate, and deterministically sort observations for target_date."""
    neo_map = payload.get("near_earth_objects")
    if not isinstance(neo_map, dict):
        raise ValueError("NASA NeoWs payload is missing 'near_earth_objects' mapping")

    raw_list = neo_map.get(target_date, [])
    if not isinstance(raw_list, list):
        raise ValueError(
            f"NASA NeoWs payload has non-list entry for date {target_date}"
        )

    observations = [
        AsteroidObservation.from_nasa_neo(item, target_date) for item in raw_list
    ]
    observations.sort(key=lambda o: (o.miss_distance_ld, o.neo_reference_id))
    return observations
