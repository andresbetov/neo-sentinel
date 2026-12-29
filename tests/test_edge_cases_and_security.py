"""Comprehensive edge-case, backfill, SVG geometry, and security tests."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from neo_sentinel.alerts import evaluate_alerts
from neo_sentinel.cli import run_scan
from neo_sentinel.config import ProjectPaths
from neo_sentinel.metrics import compute_daily_summary
from neo_sentinel.models import AsteroidObservation, DailySnapshot, sanitize_jpl_url
from neo_sentinel.nasa_client import parse_feed_observations
from neo_sentinel.radar_svg import render_radar_svg
from neo_sentinel.readme_renderer import render_dynamic_section, update_readme
from neo_sentinel.storage import persist_daily_run


def _make_raw_neo(
    *,
    neo_id: str,
    name: str,
    date: str,
    ld: str,
    km: str,
    diam_min: float = 20.0,
    diam_max: float = 45.0,
    vel_km_s: str = "12.5",
    pha: bool = False,
    sentry: Any = False,
    abs_mag_h: Any = 24.5,
    jpl_url: Any = "http://ssd.jpl.nasa.gov/sbdb.cgi?sstr=12345",
    approaches: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "neo_reference_id": neo_id,
        "name": name,
        "nasa_jpl_url": jpl_url,
        "absolute_magnitude_h": abs_mag_h,
        "estimated_diameter": {
            "meters": {
                "estimated_diameter_min": diam_min,
                "estimated_diameter_max": diam_max,
            }
        },
        "is_potentially_hazardous_asteroid": pha,
        "is_sentry_object": sentry,
        "close_approach_data": approaches
        if approaches is not None
        else [
            {
                "close_approach_date": date,
                "close_approach_date_full": f"{date} 10:15",
                "epoch_date_close_approach": None,
                "relative_velocity": {
                    "kilometers_per_second": vel_km_s,
                    "kilometers_per_hour": str(float(vel_km_s) * 3600.0),
                },
                "miss_distance": {
                    "astronomical": str(float(km) / 149_597_870.7),
                    "lunar": ld,
                    "kilometers": km,
                },
                "orbiting_body": "Earth",
            }
        ],
    }


class _StubClient:
    def __init__(self, payloads: dict[str, dict[str, Any]]) -> None:
        self._payloads = payloads

    def fetch_feed(self, target_date: str) -> dict[str, Any]:
        return self._payloads[target_date]


class TestEdgeCasesAndSecurity(unittest.TestCase):
    def test_zero_asteroid_day_pipeline(self) -> None:
        payload = {"element_count": 0, "near_earth_objects": {"2026-12-25": []}}
        obs = parse_feed_observations(payload, "2026-12-25")
        self.assertEqual(obs, [])

        summary = compute_daily_summary(obs)
        self.assertEqual(summary.total_count, 0)
        self.assertEqual(summary.threat_level, "NOMINAL")
        self.assertIsNone(summary.closest_approach_ld)

        snapshot = DailySnapshot(
            date_utc="2026-12-25",
            generated_at_utc="2026-12-25T12:00:00Z",
            summary=summary,
            objects=obs,
        )

        with tempfile.TemporaryDirectory() as tmp:
            paths = ProjectPaths(repo_root=Path(tmp))
            records, manifest, csv_rows = persist_daily_run(paths, snapshot)
            self.assertEqual(records.total_days_tracked, 1)
            self.assertEqual(records.total_observations, 0)
            self.assertIsNone(records.closest_approach)
            self.assertEqual(manifest["latest_date"], "2026-12-25")
            self.assertEqual(csv_rows, 0)

            svg = render_radar_svg(snapshot)
            ET.fromstring(svg)
            self.assertIn("No close approaches reported", svg)

            md = render_dynamic_section(snapshot, records)
            self.assertIn("No close approaches reported by NASA NeoWs", md)
            self.assertEqual(evaluate_alerts(snapshot), [])

    def test_multi_entry_close_approach_prefers_target_date_and_earth(self) -> None:
        raw = _make_raw_neo(
            neo_id="999001",
            name="(2026 MULTI)",
            date="2026-12-28",
            ld="10.0",
            km="3844000",
            approaches=[
                {
                    "close_approach_date": "2026-12-27",
                    "relative_velocity": {"kilometers_per_second": "5.0"},
                    "miss_distance": {"kilometers": "1000000", "lunar": "2.6"},
                    "orbiting_body": "Earth",
                },
                {
                    "close_approach_date": "2026-12-28",
                    "relative_velocity": {"kilometers_per_second": "8.0"},
                    "miss_distance": {"kilometers": "2000000", "lunar": "5.2"},
                    "orbiting_body": "Mars",
                },
                {
                    "close_approach_date": "2026-12-28",
                    "relative_velocity": {"kilometers_per_second": "15.0"},
                    "miss_distance": {"kilometers": "3844000", "lunar": "10.0"},
                    "orbiting_body": "Earth",
                },
            ],
        )
        obs = AsteroidObservation.from_nasa_neo(raw, "2026-12-28")
        self.assertEqual(obs.close_approach_date, "2026-12-28")
        self.assertEqual(obs.orbiting_body, "Earth")
        self.assertAlmostEqual(obs.miss_distance_ld, 10.0)
        self.assertAlmostEqual(obs.relative_velocity_km_s, 15.0)

    def test_optional_null_fields_and_url_sanitization(self) -> None:
        self.assertEqual(sanitize_jpl_url("javascript:alert(1)"), "")
        self.assertEqual(sanitize_jpl_url("data:text/html,<script>x</script>"), "")
        self.assertEqual(sanitize_jpl_url("file:///etc/passwd"), "")
        self.assertEqual(sanitize_jpl_url(None), "")
        self.assertEqual(
            sanitize_jpl_url("http://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=1"),
            "https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=1",
        )

        raw = _make_raw_neo(
            neo_id="999002",
            name="(2026 | BAD\n[NAME])",
            date="2026-12-28",
            ld="0.5",
            km="192200",
            pha=True,
            sentry=None,
            abs_mag_h=None,
            jpl_url="javascript:alert(1)",
        )
        raw["close_approach_data"][0]["close_approach_date_full"] = None

        obs = AsteroidObservation.from_nasa_neo(raw, "2026-12-28")
        self.assertIsNone(obs.absolute_magnitude_h)
        self.assertFalse(obs.is_sentry_object)
        self.assertEqual(obs.nasa_jpl_url, "")
        self.assertEqual(obs.close_approach_datetime_utc, "2026-12-28T00:00:00Z")

        # Round-trip through dict
        rt = AsteroidObservation.from_dict(obs.to_dict())
        self.assertIsNone(rt.absolute_magnitude_h)
        self.assertEqual(rt.nasa_jpl_url, "")

        # README escapes pipe/newlines/brackets and omits unsafe URL
        snap = DailySnapshot(
            date_utc="2026-12-28",
            generated_at_utc="2026-12-28T12:00:00Z",
            summary=compute_daily_summary([obs]),
            objects=[obs],
        )
        with tempfile.TemporaryDirectory() as tmp:
            paths = ProjectPaths(repo_root=Path(tmp))
            records, _, _ = persist_daily_run(paths, snap)
            md = render_dynamic_section(snap, records)
            self.assertNotIn("javascript:", md)
            self.assertIn("\\|", md)
            self.assertIn("| — |", md)

            alerts = evaluate_alerts(snap)
            self.assertEqual(len(alerts), 1)
            self.assertNotIn("javascript:", alerts[0].body_markdown)
            self.assertIn("N/A", alerts[0].body_markdown)

    def test_backfill_preserves_index_order_records_and_frontpage_latest(self) -> None:
        newer_payload = {
            "element_count": 1,
            "near_earth_objects": {
                "2026-12-28": [
                    _make_raw_neo(
                        neo_id="1001",
                        name="(2026 NEWER)",
                        date="2026-12-28",
                        ld="20.0",
                        km="7688000",
                    )
                ]
            },
        }
        older_payload = {
            "element_count": 1,
            "near_earth_objects": {
                "2026-12-20": [
                    _make_raw_neo(
                        neo_id="1002",
                        name="(2026 OLDER-CLOSEST)",
                        date="2026-12-20",
                        ld="2.5",
                        km="961000",
                        diam_max=900.0,
                        vel_km_s="35.0",
                    )
                ]
            },
        }
        client = _StubClient({"2026-12-28": newer_payload, "2026-12-20": older_payload})

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_scan(target_date="2026-12-28", repo_root=root, client=client)
            run_scan(target_date="2026-12-20", repo_root=root, client=client)

            paths = ProjectPaths(repo_root=root)
            manifest = json.loads(paths.index_file.read_text(encoding="utf-8"))
            self.assertEqual(manifest["latest_date"], "2026-12-28")
            self.assertEqual([d["date"] for d in manifest["days"]], ["2026-12-28", "2026-12-20"])

            records = json.loads(paths.records_file.read_text(encoding="utf-8"))
            self.assertEqual(records["total_days_tracked"], 2)
            self.assertEqual(records["closest_approach"]["neo_reference_id"], "1002")

            # Frontpage README & SVG remain on the latest date (2026-12-28)
            readme_text = paths.readme_file.read_text(encoding="utf-8")
            self.assertIn("Daily Orbital Status — `2026-12-28` (UTC)", readme_text)
            self.assertIn("2026 OLDER-CLOSEST", readme_text)  # In Hall of Fame

            # CSV is sorted chronologically and idempotent
            with paths.csv_file.open("r", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual([r["approach_date_utc"] for r in rows], ["2026-12-20", "2026-12-28"])

    def test_svg_extreme_distances_and_label_bounds(self) -> None:
        raws = [
            _make_raw_neo(neo_id="e1", name="(2026 SUB)", date="2026-12-28", ld="0.1", km="38440", pha=True),
            _make_raw_neo(neo_id="e2", name="(2026 MOON)", date="2026-12-28", ld="1.0", km="384400"),
            _make_raw_neo(neo_id="e3", name="(2026 MID)", date="2026-12-28", ld="51.0", km="19604400"),
            _make_raw_neo(neo_id="e4", name="(2026 FAR-LONG-NAME)", date="2026-12-28", ld="180.0", km="69192000"),
            _make_raw_neo(neo_id="3726386", name="(2015 PP291)", date="2026-12-28", ld="145.15", km="55820658"),
            _make_raw_neo(neo_id="2008006", name="(2008 FS6)", date="2026-12-28", ld="176.16", km="67747418"),
        ]
        obs = [AsteroidObservation.from_nasa_neo(r, "2026-12-28") for r in raws]
        snap = DailySnapshot(
            date_utc="2026-12-28",
            generated_at_utc="2026-12-28T12:00:00Z",
            summary=compute_daily_summary(obs),
            objects=obs,
        )
        svg = render_radar_svg(snap)
        root = ET.fromstring(svg)
        ns = {"svg": "http://www.w3.org/2000/svg"}

        callout_group = root.find(".//svg:g[@id='radar-callouts']", ns)
        self.assertIsNotNone(callout_group)
        assert callout_group is not None
        boxes: list[tuple[float, float, float, float]] = []
        for node in callout_group.findall("svg:g", ns):
            rect = node.find("svg:rect", ns)
            self.assertIsNotNone(rect)
            assert rect is not None
            x = float(rect.attrib["x"])
            y = float(rect.attrib["y"])
            w = float(rect.attrib["width"])
            h = float(rect.attrib["height"])
            self.assertGreaterEqual(x, 8.0)
            self.assertGreaterEqual(y, 68.0)
            self.assertLessEqual(x + w, 952.0)
            self.assertLessEqual(y + h, 692.0)
            boxes.append((x, y, w, h))
        self.assertEqual(len(boxes), 6)
        for i, (ax, ay, aw, ah) in enumerate(boxes):
            for bx, by, bw, bh in boxes[i + 1 :]:
                separated = (
                    ax + aw + 2.0 < bx
                    or bx + bw + 2.0 < ax
                    or ay + ah + 2.0 < by
                    or by + bh + 2.0 < ay
                )
                self.assertTrue(separated)


if __name__ == "__main__":
    unittest.main()
