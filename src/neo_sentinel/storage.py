"""Idempotent filesystem persistence for daily snapshots, records, index, and CSV."""

from __future__ import annotations

import csv
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from neo_sentinel.config import ProjectPaths, SCHEMA_VERSION
from neo_sentinel.models import (
    AllTimeRecords,
    AsteroidObservation,
    DailySnapshot,
    RecordEntry,
)

CSV_COLUMNS: tuple[str, ...] = (
    "approach_date_utc",
    "close_approach_datetime_utc",
    "neo_reference_id",
    "name",
    "is_potentially_hazardous",
    "is_sentry_object",
    "absolute_magnitude_h",
    "estimated_diameter_min_m",
    "estimated_diameter_max_m",
    "estimated_diameter_avg_m",
    "relative_velocity_km_s",
    "relative_velocity_km_h",
    "relative_velocity_mach",
    "miss_distance_km",
    "miss_distance_au",
    "miss_distance_ld",
    "orbiting_body",
    "human_diameter_scale",
    "human_velocity_scale",
    "human_distance_scale",
    "nasa_jpl_url",
)


def _atomic_write_text(path: Path, content: str) -> None:
    """Atomically write UTF-8 text via a temporary file in the same directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent),
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    _atomic_write_text(path, serialized)


def save_daily_snapshot(paths: ProjectPaths, snapshot: DailySnapshot) -> Path:
    """Persist a daily snapshot JSON idempotently under data/daily/YYYY/YYYY-MM-DD.json."""
    target = paths.daily_snapshot_file(snapshot.date_utc)
    _write_json(target, snapshot.to_dict())
    return target


def load_all_snapshots(paths: ProjectPaths) -> list[DailySnapshot]:
    """Load all persisted daily snapshots ordered chronologically by UTC date."""
    if not paths.daily_dir.exists():
        return []
    snapshots: list[DailySnapshot] = []
    for json_path in sorted(paths.daily_dir.glob("*/*.json")):
        with json_path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
        snapshots.append(DailySnapshot.from_dict(raw))
    snapshots.sort(key=lambda snap: snap.date_utc)
    return snapshots


def _make_record(
    obs: AsteroidObservation,
    *,
    value: float,
    unit: str,
    human_scale_note: str,
) -> RecordEntry:
    return RecordEntry(
        neo_reference_id=obs.neo_reference_id,
        name=obs.name,
        approach_date_utc=obs.close_approach_date,
        close_approach_datetime_utc=obs.close_approach_datetime_utc,
        value=value,
        unit=unit,
        is_potentially_hazardous=obs.is_potentially_hazardous,
        miss_distance_ld=obs.miss_distance_ld,
        miss_distance_km=obs.miss_distance_km,
        estimated_diameter_max_m=obs.estimated_diameter_max_m,
        relative_velocity_km_s=obs.relative_velocity_km_s,
        nasa_jpl_url=obs.nasa_jpl_url,
        human_scale_note=human_scale_note,
    )


def recompute_all_time_records(
    snapshots: list[DailySnapshot],
    updated_at_utc: str,
) -> AllTimeRecords:
    """Deterministically recompute cumulative all-time Hall of Fame records."""
    all_obs: list[AsteroidObservation] = [
        obs for snap in snapshots for obs in snap.objects
    ]
    unique_ids = {obs.neo_reference_id for obs in all_obs}
    pha_obs = [obs for obs in all_obs if obs.is_potentially_hazardous]

    closest = (
        min(
            all_obs,
            key=lambda o: (o.miss_distance_ld, o.close_approach_date, o.neo_reference_id),
        )
        if all_obs
        else None
    )
    largest = (
        max(
            all_obs,
            key=lambda o: (
                o.estimated_diameter_max_m,
                o.close_approach_date,
                o.neo_reference_id,
            ),
        )
        if all_obs
        else None
    )
    fastest = (
        max(
            all_obs,
            key=lambda o: (
                o.relative_velocity_km_s,
                o.close_approach_date,
                o.neo_reference_id,
            ),
        )
        if all_obs
        else None
    )
    closest_pha = (
        min(
            pha_obs,
            key=lambda o: (o.miss_distance_ld, o.close_approach_date, o.neo_reference_id),
        )
        if pha_obs
        else None
    )

    return AllTimeRecords(
        updated_at_utc=updated_at_utc,
        total_days_tracked=len(snapshots),
        total_observations=len(all_obs),
        total_unique_objects=len(unique_ids),
        total_pha_observations=len(pha_obs),
        closest_approach=(
            _make_record(
                closest,
                value=closest.miss_distance_ld,
                unit="LD",
                human_scale_note=closest.human_scale.distance_comparison,
            )
            if closest
            else None
        ),
        largest_diameter=(
            _make_record(
                largest,
                value=largest.estimated_diameter_max_m,
                unit="m",
                human_scale_note=largest.human_scale.diameter_comparison,
            )
            if largest
            else None
        ),
        fastest_velocity=(
            _make_record(
                fastest,
                value=fastest.relative_velocity_km_s,
                unit="km/s",
                human_scale_note=fastest.human_scale.velocity_comparison,
            )
            if fastest
            else None
        ),
        closest_pha=(
            _make_record(
                closest_pha,
                value=closest_pha.miss_distance_ld,
                unit="LD",
                human_scale_note=closest_pha.human_scale.distance_comparison,
            )
            if closest_pha
            else None
        ),
    )


def build_index_manifest(
    snapshots: list[DailySnapshot],
    updated_at_utc: str,
) -> dict[str, Any]:
    """Build lightweight data/index.json for the Mission Control dashboard."""
    ordered = sorted(snapshots, key=lambda s: s.date_utc, reverse=True)
    days: list[dict[str, Any]] = []
    for snap in ordered:
        year = snap.date_utc.split("-")[0]
        days.append(
            {
                "date": snap.date_utc,
                "path": f"data/daily/{year}/{snap.date_utc}.json",
                "total_count": snap.summary.total_count,
                "pha_count": snap.summary.pha_count,
                "sentry_count": snap.summary.sentry_count,
                "threat_level": snap.summary.threat_level,
                "closest_ld": snap.summary.closest_approach_ld,
                "largest_m": snap.summary.largest_diameter_max_m,
                "fastest_km_s": snap.summary.fastest_velocity_km_s,
            }
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "updated_at_utc": updated_at_utc,
        "latest_date": ordered[0].date_utc if ordered else None,
        "total_days": len(ordered),
        "days": days,
    }


def _observation_to_csv_row(obs: AsteroidObservation) -> dict[str, str]:
    return {
        "approach_date_utc": obs.close_approach_date,
        "close_approach_datetime_utc": obs.close_approach_datetime_utc,
        "neo_reference_id": obs.neo_reference_id,
        "name": obs.name,
        "is_potentially_hazardous": "true" if obs.is_potentially_hazardous else "false",
        "is_sentry_object": "true" if obs.is_sentry_object else "false",
        "absolute_magnitude_h": f"{obs.absolute_magnitude_h:.3f}" if obs.absolute_magnitude_h is not None else "",
        "estimated_diameter_min_m": f"{obs.estimated_diameter_min_m:.2f}",
        "estimated_diameter_max_m": f"{obs.estimated_diameter_max_m:.2f}",
        "estimated_diameter_avg_m": f"{obs.estimated_diameter_avg_m:.2f}",
        "relative_velocity_km_s": f"{obs.relative_velocity_km_s:.4f}",
        "relative_velocity_km_h": f"{obs.relative_velocity_km_h:.2f}",
        "relative_velocity_mach": f"{obs.relative_velocity_mach:.2f}",
        "miss_distance_km": f"{obs.miss_distance_km:.2f}",
        "miss_distance_au": f"{obs.miss_distance_au:.6f}",
        "miss_distance_ld": f"{obs.miss_distance_ld:.4f}",
        "orbiting_body": obs.orbiting_body,
        "human_diameter_scale": obs.human_scale.diameter_comparison,
        "human_velocity_scale": obs.human_scale.velocity_comparison,
        "human_distance_scale": obs.human_scale.distance_comparison,
        "nasa_jpl_url": obs.nasa_jpl_url,
    }


def upsert_asteroids_csv(
    paths: ProjectPaths,
    observations: list[AsteroidObservation],
) -> int:
    """Idempotently upsert observations into data/asteroids.csv keyed by (date, neo_id)."""
    rows_by_key: dict[tuple[str, str], dict[str, str]] = {}

    if paths.csv_file.exists():
        with paths.csv_file.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                key = (
                    row.get("approach_date_utc", ""),
                    row.get("neo_reference_id", ""),
                )
                if key[0] and key[1]:
                    rows_by_key[key] = row

    for obs in observations:
        key = (obs.close_approach_date, obs.neo_reference_id)
        rows_by_key[key] = _observation_to_csv_row(obs)

    sorted_rows = sorted(
        rows_by_key.values(),
        key=lambda r: (
            r["approach_date_utc"],
            float(r["miss_distance_ld"]),
            r["neo_reference_id"],
        ),
    )

    from io import StringIO

    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(CSV_COLUMNS), lineterminator="\n")
    writer.writeheader()
    writer.writerows(sorted_rows)
    _atomic_write_text(paths.csv_file, buffer.getvalue())
    return len(sorted_rows)


def persist_daily_run(
    paths: ProjectPaths,
    snapshot: DailySnapshot,
) -> tuple[AllTimeRecords, dict[str, Any], int]:
    """Save snapshot and idempotently update records.json, index.json, and asteroids.csv."""
    save_daily_snapshot(paths, snapshot)
    snapshots = load_all_snapshots(paths)

    records = recompute_all_time_records(snapshots, snapshot.generated_at_utc)
    _write_json(paths.records_file, records.to_dict())

    manifest = build_index_manifest(snapshots, snapshot.generated_at_utc)
    _write_json(paths.index_file, manifest)

    total_csv_rows = upsert_asteroids_csv(paths, snapshot.objects)
    return records, manifest, total_csv_rows
