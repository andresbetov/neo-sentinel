"""Strictly typed domain models and NASA NeoWs JSON parsers."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse, urlunparse

from neo_sentinel.config import AU_KM, LUNAR_DISTANCE_KM, SCHEMA_VERSION
from neo_sentinel.metrics import build_human_scale, km_s_to_mach


def sanitize_jpl_url(value: Any) -> str:
    """Validate and normalize a NASA JPL URL, permitting only http/https schemes."""
    if not isinstance(value, str):
        return ""
    raw = value.strip()
    if not raw or any(ch.isspace() or ord(ch) < 32 for ch in raw):
        return ""
    parsed = urlparse(raw)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https") or not parsed.netloc:
        return ""
    normalized_scheme = "https" if scheme == "http" else scheme
    return urlunparse(parsed._replace(scheme=normalized_scheme))


def _parse_float(value: Any, field_name: str) -> float:
    """Parse a numeric or numeric-string field with strict validation."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"Missing or invalid numeric field '{field_name}': {value!r}")
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Could not parse float for field '{field_name}': {value!r}"
        ) from exc
    if parsed != parsed or parsed in (float("inf"), float("-inf")):
        raise ValueError(f"Non-finite float for field '{field_name}': {value!r}")
    return parsed


def _parse_optional_float(value: Any, field_name: str) -> float | None:
    """Parse an optional numeric field; return None when absent/empty, raise if invalid."""
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    return _parse_float(value, field_name)


def _parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return bool(value)


def _normalize_approach_datetime_utc(
    close_approach_data: dict[str, Any],
    fallback_date: str,
) -> tuple[str, int | None]:
    """Normalize NASA's close-approach timestamp into ISO-8601 UTC."""
    epoch_raw = close_approach_data.get("epoch_date_close_approach")
    epoch_ms: int | None = None
    if epoch_raw is not None and not isinstance(epoch_raw, bool):
        try:
            epoch_ms = int(epoch_raw)
        except (TypeError, ValueError):
            epoch_ms = None

    if epoch_ms is not None:
        dt = datetime.fromtimestamp(epoch_ms / 1000.0, tz=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ"), epoch_ms

    full_str = str(close_approach_data.get("close_approach_date_full") or "").strip()
    if full_str:
        for fmt in ("%Y-%b-%d %H:%M", "%Y-%b-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                dt = datetime.strptime(full_str, fmt).replace(tzinfo=timezone.utc)
                return dt.strftime("%Y-%m-%dT%H:%M:%SZ"), None
            except ValueError:
                continue

    return f"{fallback_date}T00:00:00Z", None


def _is_earth_orbit(entry: dict[str, Any]) -> bool:
    return str(entry.get("orbiting_body") or "").strip().lower() == "earth"


def _select_close_approach(
    raw_neo: dict[str, Any],
    target_date: str,
) -> dict[str, Any]:
    """Select the close approach matching target_date and Earth when available."""
    approaches = raw_neo.get("close_approach_data")
    if not isinstance(approaches, list) or not approaches:
        raise ValueError(
            f"NEO {raw_neo.get('neo_reference_id', '?')} has no close_approach_data"
        )
    valid_entries = [entry for entry in approaches if isinstance(entry, dict)]
    if not valid_entries:
        raise ValueError("Invalid close_approach_data entry")

    for entry in valid_entries:
        if entry.get("close_approach_date") == target_date and _is_earth_orbit(entry):
            return entry
    for entry in valid_entries:
        if entry.get("close_approach_date") == target_date:
            return entry
    for entry in valid_entries:
        if _is_earth_orbit(entry):
            return entry
    return valid_entries[0]


@dataclass(frozen=True)
class HumanScaleComparisons:
    """Complementary human-scale comparisons alongside exact NASA telemetry."""

    diameter_comparison: str
    velocity_mach: float
    velocity_comparison: str
    distance_comparison: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HumanScaleComparisons":
        return cls(
            diameter_comparison=str(data["diameter_comparison"]),
            velocity_mach=_parse_float(data["velocity_mach"], "velocity_mach"),
            velocity_comparison=str(data["velocity_comparison"]),
            distance_comparison=str(data["distance_comparison"]),
        )


@dataclass(frozen=True)
class AsteroidObservation:
    """Validated technical observation of a single Near-Earth Object approach."""

    neo_reference_id: str
    name: str
    nasa_jpl_url: str
    absolute_magnitude_h: float | None
    estimated_diameter_min_m: float
    estimated_diameter_max_m: float
    estimated_diameter_avg_m: float
    is_potentially_hazardous: bool
    is_sentry_object: bool
    close_approach_date: str
    close_approach_datetime_utc: str
    epoch_date_close_approach_ms: int | None
    relative_velocity_km_s: float
    relative_velocity_km_h: float
    relative_velocity_mach: float
    miss_distance_km: float
    miss_distance_au: float
    miss_distance_ld: float
    orbiting_body: str
    human_scale: HumanScaleComparisons

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["human_scale"] = self.human_scale.to_dict()
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AsteroidObservation":
        return cls(
            neo_reference_id=str(data["neo_reference_id"]),
            name=str(data["name"]),
            nasa_jpl_url=sanitize_jpl_url(data.get("nasa_jpl_url", "")),
            absolute_magnitude_h=_parse_optional_float(
                data.get("absolute_magnitude_h"), "absolute_magnitude_h"
            ),
            estimated_diameter_min_m=_parse_float(
                data["estimated_diameter_min_m"], "estimated_diameter_min_m"
            ),
            estimated_diameter_max_m=_parse_float(
                data["estimated_diameter_max_m"], "estimated_diameter_max_m"
            ),
            estimated_diameter_avg_m=_parse_float(
                data["estimated_diameter_avg_m"], "estimated_diameter_avg_m"
            ),
            is_potentially_hazardous=_parse_bool(data["is_potentially_hazardous"]),
            is_sentry_object=_parse_bool(data.get("is_sentry_object", False)),
            close_approach_date=str(data["close_approach_date"]),
            close_approach_datetime_utc=str(data["close_approach_datetime_utc"]),
            epoch_date_close_approach_ms=(
                int(data["epoch_date_close_approach_ms"])
                if data.get("epoch_date_close_approach_ms") is not None
                else None
            ),
            relative_velocity_km_s=_parse_float(
                data["relative_velocity_km_s"], "relative_velocity_km_s"
            ),
            relative_velocity_km_h=_parse_float(
                data["relative_velocity_km_h"], "relative_velocity_km_h"
            ),
            relative_velocity_mach=_parse_float(
                data["relative_velocity_mach"], "relative_velocity_mach"
            ),
            miss_distance_km=_parse_float(data["miss_distance_km"], "miss_distance_km"),
            miss_distance_au=_parse_float(data["miss_distance_au"], "miss_distance_au"),
            miss_distance_ld=_parse_float(data["miss_distance_ld"], "miss_distance_ld"),
            orbiting_body=str(data.get("orbiting_body") or "Earth"),
            human_scale=HumanScaleComparisons.from_dict(data["human_scale"]),
        )

    @classmethod
    def from_nasa_neo(
        cls,
        raw_neo: dict[str, Any],
        target_date: str,
    ) -> "AsteroidObservation":
        """Parse and validate a single NEO object from NASA NeoWs /feed JSON."""
        neo_id = str(raw_neo.get("neo_reference_id") or raw_neo.get("id") or "").strip()
        if not neo_id:
            raise ValueError("NEO entry is missing 'neo_reference_id'")

        name = str(raw_neo.get("name") or neo_id).strip()
        jpl_url = sanitize_jpl_url(raw_neo.get("nasa_jpl_url"))

        abs_mag_h = _parse_optional_float(
            raw_neo.get("absolute_magnitude_h"), "absolute_magnitude_h"
        )

        meters_block = (raw_neo.get("estimated_diameter") or {}).get("meters") or {}
        diam_min = _parse_float(
            meters_block.get("estimated_diameter_min"),
            "estimated_diameter.meters.estimated_diameter_min",
        )
        diam_max = _parse_float(
            meters_block.get("estimated_diameter_max"),
            "estimated_diameter.meters.estimated_diameter_max",
        )
        if diam_min < 0 or diam_max < 0:
            raise ValueError(f"Negative diameter values for NEO {neo_id}")
        diam_avg = (diam_min + diam_max) / 2.0

        approach = _select_close_approach(raw_neo, target_date)
        approach_date = str(approach.get("close_approach_date") or target_date).strip()
        approach_dt_utc, epoch_ms = _normalize_approach_datetime_utc(
            approach, approach_date
        )

        vel_block = approach.get("relative_velocity") or {}
        vel_km_s = _parse_float(
            vel_block.get("kilometers_per_second"),
            "relative_velocity.kilometers_per_second",
        )
        vel_km_h_raw = vel_block.get("kilometers_per_hour")
        vel_km_h = (
            _parse_float(vel_km_h_raw, "relative_velocity.kilometers_per_hour")
            if vel_km_h_raw is not None
            else vel_km_s * 3600.0
        )
        vel_mach = km_s_to_mach(vel_km_s)

        dist_block = approach.get("miss_distance") or {}
        dist_km = _parse_float(dist_block.get("kilometers"), "miss_distance.kilometers")
        dist_au_raw = dist_block.get("astronomical")
        dist_au = (
            _parse_float(dist_au_raw, "miss_distance.astronomical")
            if dist_au_raw is not None
            else dist_km / AU_KM
        )
        dist_ld_raw = dist_block.get("lunar")
        dist_ld = (
            _parse_float(dist_ld_raw, "miss_distance.lunar")
            if dist_ld_raw is not None
            else dist_km / LUNAR_DISTANCE_KM
        )

        if dist_km < 0 or dist_ld < 0:
            raise ValueError(f"Negative miss distance for NEO {neo_id}")

        human_scale = build_human_scale(
            avg_diameter_m=diam_avg,
            max_diameter_m=diam_max,
            velocity_km_s=vel_km_s,
            miss_distance_ld=dist_ld,
        )

        return cls(
            neo_reference_id=neo_id,
            name=name,
            nasa_jpl_url=jpl_url,
            absolute_magnitude_h=round(abs_mag_h, 3) if abs_mag_h is not None else None,
            estimated_diameter_min_m=round(diam_min, 2),
            estimated_diameter_max_m=round(diam_max, 2),
            estimated_diameter_avg_m=round(diam_avg, 2),
            is_potentially_hazardous=_parse_bool(
                raw_neo.get("is_potentially_hazardous_asteroid")
            ),
            is_sentry_object=_parse_bool(raw_neo.get("is_sentry_object", False)),
            close_approach_date=approach_date,
            close_approach_datetime_utc=approach_dt_utc,
            epoch_date_close_approach_ms=epoch_ms,
            relative_velocity_km_s=round(vel_km_s, 4),
            relative_velocity_km_h=round(vel_km_h, 2),
            relative_velocity_mach=round(vel_mach, 2),
            miss_distance_km=round(dist_km, 2),
            miss_distance_au=round(dist_au, 6),
            miss_distance_ld=round(dist_ld, 4),
            orbiting_body=str(approach.get("orbiting_body") or "Earth").strip(),
            human_scale=human_scale,
        )


@dataclass(frozen=True)
class DailySummary:
    """Aggregate telemetry statistics for one UTC day."""

    total_count: int
    pha_count: int
    sentry_count: int
    threat_level: str
    closest_approach_ld: float | None
    closest_approach_km: float | None
    closest_object_name: str | None
    largest_diameter_max_m: float | None
    largest_object_name: str | None
    fastest_velocity_km_s: float | None
    fastest_object_name: str | None
    average_miss_distance_ld: float | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DailySummary":
        return cls(
            total_count=int(data["total_count"]),
            pha_count=int(data["pha_count"]),
            sentry_count=int(data.get("sentry_count", 0)),
            threat_level=str(data["threat_level"]),
            closest_approach_ld=(
                float(data["closest_approach_ld"])
                if data.get("closest_approach_ld") is not None
                else None
            ),
            closest_approach_km=(
                float(data["closest_approach_km"])
                if data.get("closest_approach_km") is not None
                else None
            ),
            closest_object_name=data.get("closest_object_name"),
            largest_diameter_max_m=(
                float(data["largest_diameter_max_m"])
                if data.get("largest_diameter_max_m") is not None
                else None
            ),
            largest_object_name=data.get("largest_object_name"),
            fastest_velocity_km_s=(
                float(data["fastest_velocity_km_s"])
                if data.get("fastest_velocity_km_s") is not None
                else None
            ),
            fastest_object_name=data.get("fastest_object_name"),
            average_miss_distance_ld=(
                float(data["average_miss_distance_ld"])
                if data.get("average_miss_distance_ld") is not None
                else None
            ),
        )


@dataclass(frozen=True)
class DailySnapshot:
    """Complete immutable daily snapshot persisted to data/daily/YYYY/YYYY-MM-DD.json."""

    date_utc: str
    generated_at_utc: str
    summary: DailySummary
    objects: list[AsteroidObservation]
    schema_version: str = SCHEMA_VERSION
    source: str = "NASA NeoWs REST API v1"

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "date_utc": self.date_utc,
            "generated_at_utc": self.generated_at_utc,
            "source": self.source,
            "summary": self.summary.to_dict(),
            "objects": [obj.to_dict() for obj in self.objects],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DailySnapshot":
        return cls(
            schema_version=str(data.get("schema_version", SCHEMA_VERSION)),
            date_utc=str(data["date_utc"]),
            generated_at_utc=str(data["generated_at_utc"]),
            source=str(data.get("source", "NASA NeoWs REST API v1")),
            summary=DailySummary.from_dict(data["summary"]),
            objects=[
                AsteroidObservation.from_dict(item) for item in data.get("objects", [])
            ],
        )


@dataclass(frozen=True)
class RecordEntry:
    """A single all-time record holder in the Hall of Fame."""

    neo_reference_id: str
    name: str
    approach_date_utc: str
    close_approach_datetime_utc: str
    value: float
    unit: str
    is_potentially_hazardous: bool
    miss_distance_ld: float
    miss_distance_km: float
    estimated_diameter_max_m: float
    relative_velocity_km_s: float
    nasa_jpl_url: str
    human_scale_note: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecordEntry":
        return cls(
            neo_reference_id=str(data["neo_reference_id"]),
            name=str(data["name"]),
            approach_date_utc=str(data["approach_date_utc"]),
            close_approach_datetime_utc=str(data["close_approach_datetime_utc"]),
            value=float(data["value"]),
            unit=str(data["unit"]),
            is_potentially_hazardous=bool(data["is_potentially_hazardous"]),
            miss_distance_ld=float(data["miss_distance_ld"]),
            miss_distance_km=float(data["miss_distance_km"]),
            estimated_diameter_max_m=float(data["estimated_diameter_max_m"]),
            relative_velocity_km_s=float(data["relative_velocity_km_s"]),
            nasa_jpl_url=sanitize_jpl_url(data.get("nasa_jpl_url", "")),
            human_scale_note=str(data["human_scale_note"]),
        )


@dataclass(frozen=True)
class AllTimeRecords:
    """Cumulative Hall of Fame records recomputed deterministically from daily data."""

    updated_at_utc: str
    total_days_tracked: int
    total_observations: int
    total_unique_objects: int
    total_pha_observations: int
    closest_approach: RecordEntry | None
    largest_diameter: RecordEntry | None
    fastest_velocity: RecordEntry | None
    closest_pha: RecordEntry | None
    schema_version: str = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "updated_at_utc": self.updated_at_utc,
            "total_days_tracked": self.total_days_tracked,
            "total_observations": self.total_observations,
            "total_unique_objects": self.total_unique_objects,
            "total_pha_observations": self.total_pha_observations,
            "closest_approach": (
                self.closest_approach.to_dict() if self.closest_approach else None
            ),
            "largest_diameter": (
                self.largest_diameter.to_dict() if self.largest_diameter else None
            ),
            "fastest_velocity": (
                self.fastest_velocity.to_dict() if self.fastest_velocity else None
            ),
            "closest_pha": self.closest_pha.to_dict() if self.closest_pha else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AllTimeRecords":
        return cls(
            schema_version=str(data.get("schema_version", SCHEMA_VERSION)),
            updated_at_utc=str(data["updated_at_utc"]),
            total_days_tracked=int(data["total_days_tracked"]),
            total_observations=int(data["total_observations"]),
            total_unique_objects=int(data["total_unique_objects"]),
            total_pha_observations=int(data["total_pha_observations"]),
            closest_approach=(
                RecordEntry.from_dict(data["closest_approach"])
                if data.get("closest_approach")
                else None
            ),
            largest_diameter=(
                RecordEntry.from_dict(data["largest_diameter"])
                if data.get("largest_diameter")
                else None
            ),
            fastest_velocity=(
                RecordEntry.from_dict(data["fastest_velocity"])
                if data.get("fastest_velocity")
                else None
            ),
            closest_pha=(
                RecordEntry.from_dict(data["closest_pha"])
                if data.get("closest_pha")
                else None
            ),
        )


@dataclass(frozen=True)
class ApproachAlert:
    """Structured close-approach alert payload for GitHub Issue automation."""

    dedup_key: str
    severity: str
    rule_triggered: str
    title: str
    labels: list[str]
    body_markdown: str
    date_utc: str
    neo_reference_id: str
    name: str
    miss_distance_ld: float
    is_potentially_hazardous: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
