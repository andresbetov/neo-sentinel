"""Realistic NASA NeoWs /feed JSON fixtures for offline unit tests."""

from __future__ import annotations

from typing import Any


def sample_neows_feed(target_date: str = "2026-12-28") -> dict[str, Any]:
    """Return a realistic NASA NeoWs /feed payload with diverse asteroid profiles."""
    return {
        "links": {
            "self": f"https://api.nasa.gov/neo/rest/v1/feed?start_date={target_date}&end_date={target_date}"
        },
        "element_count": 3,
        "near_earth_objects": {
            target_date: [
                {
                    "id": "54016476",
                    "neo_reference_id": "54016476",
                    "name": "(2020 QG)",
                    "nasa_jpl_url": "http://ssd.jpl.nasa.gov/sbdb.cgi?sstr=54016476",
                    "absolute_magnitude_h": 29.8,
                    "estimated_diameter": {
                        "meters": {
                            "estimated_diameter_min": 2.91,
                            "estimated_diameter_max": 6.51,
                        }
                    },
                    "is_potentially_hazardous_asteroid": False,
                    "is_sentry_object": False,
                    "close_approach_data": [
                        {
                            "close_approach_date": target_date,
                            "close_approach_date_full": "2026-Dec-28 04:08",
                            "epoch_date_close_approach": 1798430880000,
                            "relative_velocity": {
                                "kilometers_per_second": "12.3324",
                                "kilometers_per_hour": "44396.64",
                            },
                            "miss_distance": {
                                "astronomical": "0.00201",
                                "lunar": "0.7819",
                                "kilometers": "300562.36",
                            },
                            "orbiting_body": "Earth",
                        }
                    ],
                },
                {
                    "id": "2099942",
                    "neo_reference_id": "2099942",
                    "name": "99942 Apophis (2004 MN4)",
                    "nasa_jpl_url": "https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=2099942",
                    "absolute_magnitude_h": 19.7,
                    "estimated_diameter": {
                        "meters": {
                            "estimated_diameter_min": 310.0,
                            "estimated_diameter_max": 680.0,
                        }
                    },
                    "is_potentially_hazardous_asteroid": True,
                    "is_sentry_object": True,
                    "close_approach_data": [
                        {
                            "close_approach_date": target_date,
                            "close_approach_date_full": "2026-Dec-28 15:30",
                            "epoch_date_close_approach": 1798471800000,
                            "relative_velocity": {
                                "kilometers_per_second": "30.7285",
                                "kilometers_per_hour": "110622.60",
                            },
                            "miss_distance": {
                                "astronomical": "0.00912",
                                "lunar": "3.5477",
                                "kilometers": "1363735.88",
                            },
                            "orbiting_body": "Earth",
                        }
                    ],
                },
                {
                    "id": "3752445",
                    "neo_reference_id": "3752445",
                    "name": "(2016 JG12)",
                    "nasa_jpl_url": "https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3752445",
                    "absolute_magnitude_h": 24.3,
                    "estimated_diameter": {
                        "meters": {
                            "estimated_diameter_min": 36.69,
                            "estimated_diameter_max": 82.04,
                        }
                    },
                    "is_potentially_hazardous_asteroid": False,
                    "is_sentry_object": False,
                    "close_approach_data": [
                        {
                            "close_approach_date": target_date,
                            "close_approach_date_full": "2026-Dec-28 21:45",
                            "epoch_date_close_approach": 1798494300000,
                            "relative_velocity": {
                                "kilometers_per_second": "7.4810",
                                "kilometers_per_hour": "26931.60",
                            },
                            "miss_distance": {
                                "astronomical": "0.06841",
                                "lunar": "26.6115",
                                "kilometers": "10229460.60",
                            },
                            "orbiting_body": "Earth",
                        }
                    ],
                },
            ]
        },
    }
