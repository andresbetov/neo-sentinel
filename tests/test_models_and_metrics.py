"""Unit tests for NASA NeoWs model parsing, validation, and metrics."""

from __future__ import annotations

import unittest

from neo_sentinel.metrics import (
    classify_threat_level,
    compute_daily_summary,
    describe_diameter,
    describe_distance,
    km_s_to_mach,
)
from neo_sentinel.models import AsteroidObservation, DailySnapshot
from neo_sentinel.nasa_client import parse_feed_observations
from tests.fixtures import sample_neows_feed


class TestModelsAndMetrics(unittest.TestCase):
    def test_parse_feed_preserves_exact_technical_metrics_and_sorts(self) -> None:
        payload = sample_neows_feed("2026-12-28")
        observations = parse_feed_observations(payload, "2026-12-28")

        self.assertEqual(len(observations), 3)
        # Sorted ascending by miss_distance_ld
        self.assertEqual(
            [o.neo_reference_id for o in observations],
            ["54016476", "2099942", "3752445"],
        )

        closest = observations[0]
        self.assertEqual(closest.name, "(2020 QG)")
        self.assertTrue(closest.nasa_jpl_url.startswith("https://"))
        self.assertAlmostEqual(closest.absolute_magnitude_h, 29.8, places=2)
        self.assertAlmostEqual(closest.estimated_diameter_min_m, 2.91, places=2)
        self.assertAlmostEqual(closest.estimated_diameter_max_m, 6.51, places=2)
        self.assertAlmostEqual(closest.estimated_diameter_avg_m, 4.71, places=2)
        self.assertAlmostEqual(closest.relative_velocity_km_s, 12.3324, places=4)
        self.assertAlmostEqual(closest.relative_velocity_km_h, 44396.64, places=2)
        self.assertAlmostEqual(
            closest.relative_velocity_mach,
            round(km_s_to_mach(12.3324), 2),
            places=2,
        )
        self.assertAlmostEqual(closest.miss_distance_ld, 0.7819, places=4)
        self.assertAlmostEqual(closest.miss_distance_au, 0.00201, places=5)
        self.assertEqual(closest.close_approach_datetime_utc, "2026-12-28T04:08:00Z")
        self.assertIn("Moon orbit", closest.human_scale.distance_comparison)

        pha = observations[1]
        self.assertTrue(pha.is_potentially_hazardous)
        self.assertTrue(pha.is_sentry_object)
        self.assertIn("Eiffel Tower", pha.human_scale.diameter_comparison)

    def test_snapshot_round_trip_serialization(self) -> None:
        observations = parse_feed_observations(sample_neows_feed(), "2026-12-28")
        summary = compute_daily_summary(observations)
        snapshot = DailySnapshot(
            date_utc="2026-12-28",
            generated_at_utc="2026-12-28T12:00:00Z",
            summary=summary,
            objects=observations,
        )
        restored = DailySnapshot.from_dict(snapshot.to_dict())
        self.assertEqual(restored, snapshot)

    def test_threat_classification_and_summary(self) -> None:
        observations = parse_feed_observations(sample_neows_feed(), "2026-12-28")
        summary = compute_daily_summary(observations)
        self.assertEqual(summary.total_count, 3)
        self.assertEqual(summary.pha_count, 1)
        self.assertEqual(summary.sentry_count, 1)
        self.assertEqual(summary.threat_level, "CRITICAL")
        self.assertEqual(summary.closest_object_name, "(2020 QG)")
        self.assertEqual(summary.largest_object_name, "99942 Apophis (2004 MN4)")
        self.assertEqual(summary.fastest_object_name, "99942 Apophis (2004 MN4)")

        # Only distant non-PHA object -> NOMINAL
        self.assertEqual(classify_threat_level([observations[2]]), "NOMINAL")
        # Empty day -> NOMINAL with None extremes
        empty_summary = compute_daily_summary([])
        self.assertEqual(empty_summary.threat_level, "NOMINAL")
        self.assertIsNone(empty_summary.closest_approach_ld)

    def test_invalid_numeric_raises_value_error(self) -> None:
        bad_neo = {
            "neo_reference_id": "999",
            "name": "Bad Asteroid",
            "absolute_magnitude_h": "not-a-number",
            "estimated_diameter": {
                "meters": {"estimated_diameter_min": 10, "estimated_diameter_max": 20}
            },
            "close_approach_data": [],
        }
        with self.assertRaises(ValueError):
            AsteroidObservation.from_nasa_neo(bad_neo, "2026-12-28")

    def test_human_scale_helpers(self) -> None:
        self.assertIn("city bus", describe_diameter(24.0, 30.0))
        self.assertIn("Boeing 747", describe_diameter(70.0, 90.0))
        self.assertIn("Burj Khalifa", describe_diameter(900.0, 1200.0))
        self.assertIn("closer than the Moon", describe_distance(0.5))
        self.assertIn("Earth-Moon distance", describe_distance(4.2))


if __name__ == "__main__":
    unittest.main()
