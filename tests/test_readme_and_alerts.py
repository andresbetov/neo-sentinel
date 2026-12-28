"""Unit tests for README marker updates and close-approach alert rules."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from neo_sentinel.alerts import evaluate_alerts, write_alerts_json
from neo_sentinel.config import ProjectPaths, README_END_MARKER, README_START_MARKER
from neo_sentinel.metrics import compute_daily_summary
from neo_sentinel.models import DailySnapshot
from neo_sentinel.nasa_client import parse_feed_observations
from neo_sentinel.readme_renderer import update_readme
from neo_sentinel.storage import persist_daily_run
from tests.fixtures import sample_neows_feed


class TestReadmeAndAlerts(unittest.TestCase):
    def test_readme_update_preserves_static_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = ProjectPaths(repo_root=Path(tmpdir))
            custom_header = "# Custom Header\n"
            custom_footer = "\n## Custom Footer\nDo not overwrite.\n"
            paths.readme_file.write_text(
                f"{custom_header}{README_START_MARKER}\nold\n{README_END_MARKER}{custom_footer}",
                encoding="utf-8",
            )

            observations = parse_feed_observations(sample_neows_feed(), "2026-12-28")
            snapshot = DailySnapshot(
                date_utc="2026-12-28",
                generated_at_utc="2026-12-28T12:00:00Z",
                summary=compute_daily_summary(observations),
                objects=observations,
            )
            records, _, _ = persist_daily_run(paths, snapshot)

            update_readme(paths.readme_file, snapshot, records)
            content = paths.readme_file.read_text(encoding="utf-8")

            self.assertTrue(content.startswith(custom_header))
            self.assertTrue(content.endswith(custom_footer))
            self.assertIn("./assets/radar-today.svg", content)
            self.assertIn("99942 Apophis", content)
            self.assertIn("All-Time Hall of Fame", content)
            self.assertIn("Mach", content)

    def test_alerts_trigger_for_sub_lunar_and_close_pha(self) -> None:
        observations = parse_feed_observations(sample_neows_feed(), "2026-12-28")
        snapshot = DailySnapshot(
            date_utc="2026-12-28",
            generated_at_utc="2026-12-28T12:00:00Z",
            summary=compute_daily_summary(observations),
            objects=observations,
        )
        alerts = evaluate_alerts(snapshot)
        # 54016476 (< 1 LD -> CRITICAL) and 2099942 (PHA < 5 LD -> HIGH); 3752445 does not alert
        self.assertEqual(len(alerts), 2)
        self.assertEqual(alerts[0].severity, "CRITICAL")
        self.assertEqual(alerts[0].dedup_key, "neo-sentinel-alert:2026-12-28:54016476")
        self.assertIn("<!-- neo-sentinel-alert:2026-12-28:54016476 -->", alerts[0].body_markdown)

        self.assertEqual(alerts[1].severity, "HIGH")
        self.assertEqual(alerts[1].dedup_key, "neo-sentinel-alert:2026-12-28:2099942")

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "alerts.json"
            write_alerts_json(alerts, out_path)
            data = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(data["alert_count"], 2)


if __name__ == "__main__":
    unittest.main()
