"""Unit tests for idempotent storage, Hall of Fame records, index, and CSV."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from neo_sentinel.config import ProjectPaths
from neo_sentinel.metrics import compute_daily_summary
from neo_sentinel.models import DailySnapshot
from neo_sentinel.nasa_client import parse_feed_observations
from neo_sentinel.storage import persist_daily_run
from tests.fixtures import sample_neows_feed


class TestStorageIdempotency(unittest.TestCase):
    def test_repeated_daily_run_is_strictly_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = ProjectPaths(repo_root=Path(tmpdir))
            observations = parse_feed_observations(
                sample_neows_feed("2026-12-28"), "2026-12-28"
            )
            snapshot = DailySnapshot(
                date_utc="2026-12-28",
                generated_at_utc="2026-12-28T12:00:00Z",
                summary=compute_daily_summary(observations),
                objects=observations,
            )

            records_1, manifest_1, csv_rows_1 = persist_daily_run(paths, snapshot)
            records_2, manifest_2, csv_rows_2 = persist_daily_run(paths, snapshot)

            self.assertEqual(csv_rows_1, 3)
            self.assertEqual(csv_rows_2, 3)
            self.assertEqual(records_1.to_dict(), records_2.to_dict())
            self.assertEqual(manifest_1, manifest_2)

            # Verify CSV has exactly 3 data rows and no duplicates
            with paths.csv_file.open("r", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[0]["neo_reference_id"], "54016476")

            # Verify daily snapshot and index.json on disk
            self.assertTrue(paths.daily_snapshot_file("2026-12-28").exists())
            index_data = json.loads(paths.index_file.read_text(encoding="utf-8"))
            self.assertEqual(index_data["latest_date"], "2026-12-28")
            self.assertEqual(index_data["total_days"], 1)

    def test_multi_day_records_and_manifest_ordering(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = ProjectPaths(repo_root=Path(tmpdir))
            obs_day1 = parse_feed_observations(
                sample_neows_feed("2026-12-27"), "2026-12-27"
            )
            obs_day2 = parse_feed_observations(
                sample_neows_feed("2026-12-28"), "2026-12-28"
            )

            snap1 = DailySnapshot(
                date_utc="2026-12-27",
                generated_at_utc="2026-12-27T12:00:00Z",
                summary=compute_daily_summary(obs_day1),
                objects=obs_day1,
            )
            snap2 = DailySnapshot(
                date_utc="2026-12-28",
                generated_at_utc="2026-12-28T12:00:00Z",
                summary=compute_daily_summary(obs_day2),
                objects=obs_day2,
            )

            persist_daily_run(paths, snap1)
            records, manifest, csv_rows = persist_daily_run(paths, snap2)

            self.assertEqual(records.total_days_tracked, 2)
            self.assertEqual(records.total_observations, 6)
            self.assertEqual(records.total_unique_objects, 3)
            self.assertEqual(records.total_pha_observations, 2)
            self.assertEqual(csv_rows, 6)
            self.assertEqual(
                [d["date"] for d in manifest["days"]],
                ["2026-12-28", "2026-12-27"],
            )


if __name__ == "__main__":
    unittest.main()
