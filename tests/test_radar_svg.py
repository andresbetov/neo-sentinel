"""Unit tests for the logarithmic dark-mode SVG radar renderer."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from neo_sentinel.metrics import compute_daily_summary
from neo_sentinel.models import DailySnapshot
from neo_sentinel.nasa_client import parse_feed_observations
from neo_sentinel.radar_svg import _ld_to_radius, render_radar_svg
from tests.fixtures import sample_neows_feed


class TestRadarSvg(unittest.TestCase):
    def test_svg_is_well_formed_xml_and_deterministic(self) -> None:
        observations = parse_feed_observations(
            sample_neows_feed("2026-12-28"), "2026-12-28"
        )
        snapshot = DailySnapshot(
            date_utc="2026-12-28",
            generated_at_utc="2026-12-28T12:00:00Z",
            summary=compute_daily_summary(observations),
            objects=observations,
        )

        svg_1 = render_radar_svg(snapshot)
        svg_2 = render_radar_svg(snapshot)
        self.assertEqual(svg_1, svg_2)

        root = ET.fromstring(svg_1)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertIn("1 LD", svg_1)
        self.assertIn("5 LD", svg_1)
        self.assertIn("15 LD", svg_1)
        self.assertIn("50 LD", svg_1)
        self.assertIn("STATUS: CRITICAL", svg_1)
        self.assertIn("99942 Apophis", svg_1)

    def test_logarithmic_scale_is_monotonic(self) -> None:
        radii = [_ld_to_radius(ld) for ld in (0.1, 1.0, 5.0, 15.0, 50.0, 100.0)]
        self.assertEqual(radii, sorted(radii))
        self.assertEqual(len(set(radii)), len(radii))

    def test_empty_snapshot_renders_valid_svg(self) -> None:
        snapshot = DailySnapshot(
            date_utc="2026-12-28",
            generated_at_utc="2026-12-28T12:00:00Z",
            summary=compute_daily_summary([]),
            objects=[],
        )
        svg = render_radar_svg(snapshot)
        ET.fromstring(svg)
        self.assertIn("STATUS: NOMINAL", svg)


if __name__ == "__main__":
    unittest.main()
