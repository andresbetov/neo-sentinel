"""Unit tests for the Mission Control SVG radar renderer."""

from __future__ import annotations

import json
import math
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from neo_sentinel.metrics import compute_daily_summary
from neo_sentinel.models import DailySnapshot
from neo_sentinel.nasa_client import parse_feed_observations
from neo_sentinel.radar_svg import (
    assign_radar_angles,
    hash_angle,
    ld_to_radius,
    marker_color,
    radar_scale_max,
    render_radar_svg,
)
from tests.fixtures import sample_neows_feed

_NS = {"svg": "http://www.w3.org/2000/svg"}
_REPO_ROOT = Path(__file__).resolve().parents[1]


def _snapshot_from_fixture() -> DailySnapshot:
    observations = parse_feed_observations(sample_neows_feed("2026-12-28"), "2026-12-28")
    return DailySnapshot(
        date_utc="2026-12-28",
        generated_at_utc="2026-12-28T12:00:00Z",
        summary=compute_daily_summary(observations),
        objects=observations,
    )


def _callout_boxes(svg_text: str) -> list[tuple[str, float, float, float, float]]:
    root = ET.fromstring(svg_text)
    boxes: list[tuple[str, float, float, float, float]] = []
    group = root.find(".//svg:g[@id='radar-callouts']", _NS)
    if group is None:
        return boxes
    for node in group.findall("svg:g", _NS):
        rect = node.find("svg:rect", _NS)
        assert rect is not None
        boxes.append(
            (
                node.attrib.get("id", ""),
                float(rect.attrib["x"]),
                float(rect.attrib["y"]),
                float(rect.attrib["width"]),
                float(rect.attrib["height"]),
            )
        )
    return boxes


def _boxes_overlap(
    a: tuple[str, float, float, float, float],
    b: tuple[str, float, float, float, float],
    pad: float = 2.0,
) -> bool:
    _, ax, ay, aw, ah = a
    _, bx, by, bw, bh = b
    return not (
        ax + aw + pad < bx
        or bx + bw + pad < ax
        or ay + ah + pad < by
        or by + bh + pad < ay
    )


class TestRadarSvg(unittest.TestCase):
    def test_svg_is_well_formed_xml_and_deterministic(self) -> None:
        snapshot = _snapshot_from_fixture()
        svg_1 = render_radar_svg(snapshot)
        svg_2 = render_radar_svg(snapshot)
        self.assertEqual(svg_1, svg_2)

        root = ET.fromstring(svg_1)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertIn("1 LD", svg_1)
        self.assertIn("5 LD", svg_1)
        self.assertIn("20 LD", svg_1)
        self.assertIn("50 LD", svg_1)
        self.assertIn("100 LD", svg_1)
        self.assertIn("200 LD", svg_1)
        self.assertIn("0°", svg_1)
        self.assertIn("90°", svg_1)
        self.assertIn("180°", svg_1)
        self.assertIn("270°", svg_1)
        self.assertIn("CRITICAL", svg_1)
        self.assertIn("99942 Apophis", svg_1)
        self.assertIn("2026-12-28 UTC", svg_1)
        self.assertIn("3 objects", svg_1)
        self.assertIn("Source: NASA NeoWs / JPL CNEOS", svg_1)
        self.assertNotIn("<script", svg_1.lower())
        self.assertNotIn("https://", svg_1.replace('xmlns="http://www.w3.org/2000/svg"', ""))

    def test_exact_nasa_values_are_preserved(self) -> None:
        snapshot = _snapshot_from_fixture()
        svg = render_radar_svg(snapshot)
        self.assertIn("0.78 LD", svg)
        self.assertIn("300,562 km", svg)
        self.assertIn("12.33 km/s", svg)
        self.assertIn("2.9-6.5 m", svg)
        self.assertIn("3.55 LD", svg)
        self.assertIn("1,363,736 km", svg)
        self.assertIn("30.73 km/s", svg)
        self.assertIn("310.0-680.0 m", svg)
        self.assertIn("26.61 LD", svg)
        self.assertIn("10,229,461 km", svg)
        self.assertIn("7.48 km/s", svg)
        self.assertIn("PHA", svg)
        self.assertIn("Sentry", svg)

    def test_logarithmic_scale_is_monotonic(self) -> None:
        radii = [ld_to_radius(ld, 200.0, 228.0) for ld in (0.1, 1.0, 5.0, 20.0, 50.0, 100.0, 200.0)]
        self.assertEqual(radii, sorted(radii))
        self.assertEqual(len(set(radii)), len(radii))
        self.assertAlmostEqual(ld_to_radius(0.0, 200.0, 228.0), 0.0)
        self.assertAlmostEqual(ld_to_radius(200.0, 200.0, 228.0), 228.0)

    def test_dashboard_angle_algorithm_matches_live_radar(self) -> None:
        snapshot_path = _REPO_ROOT / "data" / "daily" / "2026" / "2026-12-28.json"
        snapshot = DailySnapshot.from_dict(json.loads(snapshot_path.read_text(encoding="utf-8")))
        angles = assign_radar_angles(snapshot.objects)
        expected = {
            "3735628": 2.6861339861362143,
            "3972413": 5.119162446528049,
            "3837511": 1.224260564064771,
            "3884027": 3.6225708100679697,
            "3726386": 5.985016838711623,
            "3407677": 2.170708008615236,
            "3469644": 4.524655273800903,
        }
        self.assertEqual(set(angles), set(expected))
        for neo_id, angle in expected.items():
            self.assertAlmostEqual(angles[neo_id], angle, places=12)
        self.assertAlmostEqual(hash_angle("3735628"), 1.623448734025544, places=12)
        self.assertEqual(radar_scale_max(snapshot.objects), 200.0)

        svg = render_radar_svg(snapshot)
        self.assertIn("(2015 XN)", svg)
        self.assertIn("51.04 LD", svg)
        self.assertIn("4.64 km/s", svg)
        self.assertIn("19,628,957 km", svg)
        self.assertIn("41.51 km/s", svg)
        self.assertIn("1,306.3 m", svg)  # not required visually, but peak uses 41.51
        self.assertIn("CLOSEST: (2015 XN)", svg)
        self.assertIn("51.0413 LD", svg)
        self.assertIn("0 PHA", svg)
        self.assertIn("Largest 1,306.3 m", svg)
        self.assertIn("Mach 121", svg)

    def test_callouts_do_not_overlap_or_clip(self) -> None:
        snapshot_path = _REPO_ROOT / "data" / "daily" / "2026" / "2026-12-28.json"
        snapshot = DailySnapshot.from_dict(json.loads(snapshot_path.read_text(encoding="utf-8")))
        boxes = _callout_boxes(render_radar_svg(snapshot))
        self.assertEqual(len(boxes), 7)
        for box in boxes:
            _, x, y, w, h = box
            self.assertGreaterEqual(x, 8.0)
            self.assertGreaterEqual(y, 68.0)
            self.assertLessEqual(x + w, 952.0)
            self.assertLessEqual(y + h, 692.0)
        for i, left in enumerate(boxes):
            for right in boxes[i + 1 :]:
                self.assertFalse(_boxes_overlap(left, right), f"{left[0]} overlaps {right[0]}")

    def test_threat_marker_encodings(self) -> None:
        snapshot = _snapshot_from_fixture()
        by_id = {obs.neo_reference_id: obs for obs in snapshot.objects}
        self.assertEqual(marker_color(by_id["54016476"]), "#F87171")
        self.assertEqual(marker_color(by_id["2099942"]), "#FB923C")
        self.assertEqual(marker_color(by_id["3752445"]), "#34D399")
        svg = render_radar_svg(snapshot)
        self.assertIn("<polygon", svg)
        self.assertIn("#F87171", svg)
        self.assertIn("#FB923C", svg)

    def test_empty_snapshot_renders_valid_svg(self) -> None:
        snapshot = DailySnapshot(
            date_utc="2026-12-28",
            generated_at_utc="2026-12-28T12:00:00Z",
            summary=compute_daily_summary([]),
            objects=[],
        )
        svg = render_radar_svg(snapshot)
        ET.fromstring(svg)
        self.assertIn("NOMINAL", svg)
        self.assertIn("No close approaches reported", svg)
        self.assertIn("0 objects", svg)

    def test_angles_cover_full_circle(self) -> None:
        snapshot_path = _REPO_ROOT / "data" / "daily" / "2026" / "2026-12-28.json"
        snapshot = DailySnapshot.from_dict(json.loads(snapshot_path.read_text(encoding="utf-8")))
        angles = list(assign_radar_angles(snapshot.objects).values())
        self.assertTrue(all(0.0 <= angle < math.pi * 2.0 for angle in angles))
        self.assertGreater(max(angles) - min(angles), math.pi)


if __name__ == "__main__":
    unittest.main()
