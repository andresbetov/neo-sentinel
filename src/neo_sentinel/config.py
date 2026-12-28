"""Configuration constants and project path layout for NEO Sentinel."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Astronomical and physical constants
LUNAR_DISTANCE_KM: float = 384_400.0
AU_KM: float = 149_597_870.7
SPEED_OF_SOUND_KM_S: float = 0.343

# Close-approach alert thresholds (in Lunar Distances)
PHA_ALERT_MAX_LD: float = 5.0
ANY_ALERT_MAX_LD: float = 1.0
ELEVATED_APPROACH_MAX_LD: float = 10.0

# NASA NeoWs API configuration
NASA_NEOWS_FEED_URL: str = "https://api.nasa.gov/neo/rest/v1/feed"
DEFAULT_API_KEY: str = "DEMO_KEY"
DEFAULT_TIMEOUT_SECONDS: float = 20.0
DEFAULT_MAX_RETRIES: int = 4
DEFAULT_BACKOFF_BASE_SECONDS: float = 2.0
USER_AGENT: str = "neo-sentinel/1.0 (+https://github.com/neo-sentinel)"

# README dynamic section markers
README_START_MARKER: str = "<!-- NEO_SENTINEL:START -->"
README_END_MARKER: str = "<!-- NEO_SENTINEL:END -->"

SCHEMA_VERSION: str = "1.0"


def resolve_api_key(explicit_key: str | None = None) -> str:
    """Return the NASA API key from explicit arg, env var, or DEMO_KEY fallback."""
    if explicit_key and explicit_key.strip():
        return explicit_key.strip()
    env_key = os.environ.get("NASA_API_KEY", "").strip()
    return env_key if env_key else DEFAULT_API_KEY


@dataclass(frozen=True)
class ProjectPaths:
    """Resolved filesystem paths rooted at a repository directory."""

    repo_root: Path

    @property
    def data_dir(self) -> Path:
        return self.repo_root / "data"

    @property
    def daily_dir(self) -> Path:
        return self.data_dir / "daily"

    @property
    def records_file(self) -> Path:
        return self.data_dir / "records.json"

    @property
    def index_file(self) -> Path:
        return self.data_dir / "index.json"

    @property
    def csv_file(self) -> Path:
        return self.data_dir / "asteroids.csv"

    @property
    def assets_dir(self) -> Path:
        return self.repo_root / "assets"

    @property
    def radar_svg_file(self) -> Path:
        return self.assets_dir / "radar-today.svg"

    @property
    def readme_file(self) -> Path:
        return self.repo_root / "README.md"

    def daily_snapshot_file(self, date_utc: str) -> Path:
        year = date_utc.split("-")[0]
        return self.daily_dir / year / f"{date_utc}.json"
