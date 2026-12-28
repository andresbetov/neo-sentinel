"""Astronomical conversions, human-scale comparisons, and threat telemetry."""

from __future__ import annotations

from typing import TYPE_CHECKING

from neo_sentinel.config import (
    ANY_ALERT_MAX_LD,
    ELEVATED_APPROACH_MAX_LD,
    PHA_ALERT_MAX_LD,
    SPEED_OF_SOUND_KM_S,
)

if TYPE_CHECKING:
    from neo_sentinel.models import (
        AsteroidObservation,
        DailySummary,
        HumanScaleComparisons,
    )

# Reference lengths in meters for complementary human-scale annotations
_CITY_BUS_M: float = 12.0
_BOEING_747_M: float = 70.6
_FOOTBALL_PITCH_M: float = 105.0
_EIFFEL_TOWER_M: float = 330.0
_BURJ_KHALIFA_M: float = 828.0
_CONCORDE_MACH: float = 2.02


def km_s_to_mach(velocity_km_s: float) -> float:
    """Convert relative velocity in km/s to Mach number (sea-level standard)."""
    return velocity_km_s / SPEED_OF_SOUND_KM_S


def describe_diameter(avg_m: float, max_m: float) -> str:
    """Build a human-scale size comparison using the average estimated diameter."""
    ref = avg_m if avg_m > 0 else max_m
    if ref < 5.0:
        return f"~{ref:.1f} m (compact car scale)"
    if ref < 40.0:
        buses = ref / _CITY_BUS_M
        return f"~{buses:.1f}x city bus"
    if ref < 110.0:
        planes = ref / _BOEING_747_M
        return f"~{planes:.1f}x Boeing 747 length"
    if ref < 260.0:
        pitches = ref / _FOOTBALL_PITCH_M
        return f"~{pitches:.1f}x football pitch"
    if ref < 700.0:
        towers = ref / _EIFFEL_TOWER_M
        return f"~{towers:.1f}x Eiffel Tower"
    burj = ref / _BURJ_KHALIFA_M
    return f"~{burj:.1f}x Burj Khalifa"


def describe_velocity(velocity_km_s: float) -> str:
    """Build a human-scale speed comparison complementing km/s and km/h."""
    mach = km_s_to_mach(velocity_km_s)
    concorde_mult = mach / _CONCORDE_MACH
    return f"Mach {mach:.1f} (~{concorde_mult:.0f}x Concorde)"


def describe_distance(miss_distance_ld: float) -> str:
    """Build a human-scale proximity comparison in Earth-Moon distances."""
    if miss_distance_ld < 1.0:
        return f"{miss_distance_ld:.2f}x Moon orbit (closer than the Moon)"
    return f"{miss_distance_ld:.2f}x Earth-Moon distance"


def build_human_scale(
    avg_diameter_m: float,
    max_diameter_m: float,
    velocity_km_s: float,
    miss_distance_ld: float,
) -> "HumanScaleComparisons":
    """Compute complementary human-scale annotations without replacing NASA metrics."""
    from neo_sentinel.models import HumanScaleComparisons

    return HumanScaleComparisons(
        diameter_comparison=describe_diameter(avg_diameter_m, max_diameter_m),
        velocity_mach=round(km_s_to_mach(velocity_km_s), 2),
        velocity_comparison=describe_velocity(velocity_km_s),
        distance_comparison=describe_distance(miss_distance_ld),
    )


def classify_threat_level(observations: list["AsteroidObservation"]) -> str:
    """Classify daily orbital proximity status as NOMINAL, ELEVATED, or CRITICAL."""
    if any(
        obs.miss_distance_ld < ANY_ALERT_MAX_LD
        or (obs.is_potentially_hazardous and obs.miss_distance_ld < PHA_ALERT_MAX_LD)
        for obs in observations
    ):
        return "CRITICAL"

    if any(
        obs.is_potentially_hazardous or obs.miss_distance_ld < ELEVATED_APPROACH_MAX_LD
        for obs in observations
    ):
        return "ELEVATED"

    return "NOMINAL"


def compute_daily_summary(observations: list["AsteroidObservation"]) -> "DailySummary":
    """Compute aggregate telemetry statistics for a day's observations."""
    from neo_sentinel.models import DailySummary

    if not observations:
        return DailySummary(
            total_count=0,
            pha_count=0,
            sentry_count=0,
            threat_level="NOMINAL",
            closest_approach_ld=None,
            closest_approach_km=None,
            closest_object_name=None,
            largest_diameter_max_m=None,
            largest_object_name=None,
            fastest_velocity_km_s=None,
            fastest_object_name=None,
            average_miss_distance_ld=None,
        )

    closest = min(observations, key=lambda o: (o.miss_distance_ld, o.neo_reference_id))
    largest = max(
        observations,
        key=lambda o: (o.estimated_diameter_max_m, o.neo_reference_id),
    )
    fastest = max(
        observations,
        key=lambda o: (o.relative_velocity_km_s, o.neo_reference_id),
    )
    avg_ld = sum(o.miss_distance_ld for o in observations) / len(observations)

    return DailySummary(
        total_count=len(observations),
        pha_count=sum(1 for o in observations if o.is_potentially_hazardous),
        sentry_count=sum(1 for o in observations if o.is_sentry_object),
        threat_level=classify_threat_level(observations),
        closest_approach_ld=round(closest.miss_distance_ld, 4),
        closest_approach_km=round(closest.miss_distance_km, 2),
        closest_object_name=closest.name,
        largest_diameter_max_m=round(largest.estimated_diameter_max_m, 2),
        largest_object_name=largest.name,
        fastest_velocity_km_s=round(fastest.relative_velocity_km_s, 4),
        fastest_object_name=fastest.name,
        average_miss_distance_ld=round(avg_ld, 4),
    )
