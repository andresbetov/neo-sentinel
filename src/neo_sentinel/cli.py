"""Command-line interface for NEO Sentinel daily scans and historical backfills."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from neo_sentinel.alerts import evaluate_alerts, write_alerts_json
from neo_sentinel.config import ProjectPaths, resolve_api_key
from neo_sentinel.metrics import compute_daily_summary
from neo_sentinel.models import DailySnapshot
from neo_sentinel.nasa_client import NasaApiError, NasaNeoWsClient, parse_feed_observations
from neo_sentinel.radar_svg import write_radar_svg
from neo_sentinel.readme_renderer import update_readme
from neo_sentinel.storage import load_all_snapshots, persist_daily_run


def _validate_date(value: str) -> str:
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid date '{value}': expected YYYY-MM-DD format."
        ) from exc
    return parsed.strftime("%Y-%m-%d")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="neo-sentinel",
        description="Fetch NASA NeoWs close-approach telemetry and update repository artifacts.",
    )
    parser.add_argument(
        "--date",
        type=_validate_date,
        default=None,
        help="Target UTC date in YYYY-MM-DD format (defaults to current UTC date).",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root directory (defaults to current working directory).",
    )
    parser.add_argument(
        "--alerts-out",
        type=Path,
        default=None,
        help="Optional output path to write critical close-approach alert payloads as JSON.",
    )
    parser.add_argument(
        "--api-key",
        type=str,
        default=None,
        help="Optional NASA API key (overrides NASA_API_KEY env var and DEMO_KEY).",
    )
    parser.add_argument(
        "--skip-readme",
        action="store_true",
        help="Skip updating README.md (useful when backfilling historical dates).",
    )
    parser.add_argument(
        "--skip-radar",
        action="store_true",
        help="Skip regenerating assets/radar-today.svg.",
    )
    return parser


def run_scan(
    *,
    target_date: str,
    repo_root: Path,
    api_key: str | None = None,
    alerts_out: Path | None = None,
    skip_readme: bool = False,
    skip_radar: bool = False,
    client: NasaNeoWsClient | None = None,
) -> int:
    """Execute one full NEO Sentinel scan cycle."""
    paths = ProjectPaths(repo_root=repo_root.resolve())
    resolved_key = resolve_api_key(api_key)
    nasa_client = client or NasaNeoWsClient(api_key=resolved_key)

    payload = nasa_client.fetch_feed(target_date)
    observations = parse_feed_observations(payload, target_date)
    summary = compute_daily_summary(observations)
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    snapshot = DailySnapshot(
        date_utc=target_date,
        generated_at_utc=generated_at_utc,
        summary=summary,
        objects=observations,
    )

    records, manifest, csv_rows = persist_daily_run(paths, snapshot)

    # Keep README.md and radar-today.svg synchronized with the latest date on backfill
    latest_date = manifest.get("latest_date")
    frontpage_snapshot = snapshot
    if latest_date and latest_date != target_date:
        all_snapshots = load_all_snapshots(paths)
        if all_snapshots:
            frontpage_snapshot = all_snapshots[-1]

    if not skip_radar:
        write_radar_svg(frontpage_snapshot, paths.radar_svg_file)

    if not skip_readme:
        update_readme(paths.readme_file, frontpage_snapshot, records)

    alerts = evaluate_alerts(snapshot)
    if alerts_out is not None:
        write_alerts_json(alerts, alerts_out)

    print(
        f"[NEO Sentinel] {target_date} UTC | "
        f"Objects: {summary.total_count} | PHA: {summary.pha_count} | "
        f"Threat: {summary.threat_level} | Alerts: {len(alerts)} | "
        f"CSV rows: {csv_rows}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    target_date = args.date or datetime.now(timezone.utc).strftime("%Y-%m-%d")

    try:
        return run_scan(
            target_date=target_date,
            repo_root=args.repo_root,
            api_key=args.api_key,
            alerts_out=args.alerts_out,
            skip_readme=args.skip_readme,
            skip_radar=args.skip_radar,
        )
    except NasaApiError as exc:
        print(f"[NEO Sentinel] ERROR: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"[NEO Sentinel] FATAL: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
