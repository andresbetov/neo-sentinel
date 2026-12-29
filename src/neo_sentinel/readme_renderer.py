"""Deterministic README.md updater preserving static documentation sections."""

from __future__ import annotations

from pathlib import Path

from neo_sentinel.config import README_END_MARKER, README_START_MARKER
from neo_sentinel.models import (
    AllTimeRecords,
    DailySnapshot,
    RecordEntry,
    sanitize_jpl_url,
)
from neo_sentinel.storage import _atomic_write_text

STATIC_README_TEMPLATE = f"""# NEO Sentinel — Automated NASA Asteroid Proximity Monitor

[![Daily Orbit Scan](https://github.com/andresbetov/neo-sentinel/actions/workflows/daily-orbit-scan.yml/badge.svg)](https://github.com/andresbetov/neo-sentinel/actions/workflows/daily-orbit-scan.yml)
[![Deploy Mission Control Dashboard](https://github.com/andresbetov/neo-sentinel/actions/workflows/deploy-mission-control.yml/badge.svg)](https://github.com/andresbetov/neo-sentinel/actions/workflows/deploy-mission-control.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-34D399.svg)](./LICENSE)
[![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Live-38BDF8.svg)](https://andresbetov.github.io/neo-sentinel/)
[![Data: NASA NeoWs](https://img.shields.io/badge/Data-NASA%20NeoWs-0B3D91.svg)](https://api.nasa.gov/)

**NEO Sentinel** is an automated orbital telemetry pipeline powered by **GitHub Actions** and the **NASA NeoWs (Near-Earth Object Web Service)** API. Every day at **12:00 UTC (07:00 America/Bogota)**, it fetches every asteroid making a close approach to Earth, archives exact NASA technical telemetry alongside human-scale comparisons, regenerates a logarithmic dark-mode SVG radar, updates the All-Time Hall of Fame, deploys the interactive **Mission Control** dashboard to GitHub Pages, and opens deduplicated GitHub Issue alerts for critical close approaches.

{README_START_MARKER}
*Awaiting first orbital scan.*
{README_END_MARKER}

---

## Architecture

```text
src/neo_sentinel/
├── config.py           # Astronomical constants (LD, AU, Mach), thresholds, paths
├── models.py           # Typed dataclasses & strict NASA NeoWs JSON validation
├── nasa_client.py      # Resilient HTTP client with timeouts & exponential backoff
├── metrics.py          # Exact physical conversions, threat levels & human-scale notes
├── storage.py          # Idempotent daily JSON, records.json, index.json & asteroids.csv
├── radar_svg.py        # Pure-Python Mission Control SVG orbital radar
├── readme_renderer.py  # Marker-bounded deterministic README updater
├── alerts.py           # Critical approach rules & deduplicated GitHub Issue payloads
└── cli.py              # CLI entry point for daily cron runs & historical backfills
```

- **Zero external Python runtime dependencies:** runs strictly on the Python 3.11+ standard library so GitHub Actions executes in seconds with zero dependency breakage.
- **100% Idempotent storage:** re-running any date updates `data/daily/YYYY/YYYY-MM-DD.json`, recomputes `data/records.json` and `data/index.json`, and upserts `data/asteroids.csv` keyed by `(approach_date_utc, neo_reference_id)` without creating duplicates.
- **Automated critical alerts:** opens a deduplicated GitHub Issue whenever a Potentially Hazardous Asteroid (PHA) passes closer than **5.0 LD** or any NEO passes inside the Moon's orbit (**< 1.0 LD**).

## Dataset & Interactive Mission Control

- **Daily Snapshots:** `data/daily/YYYY/YYYY-MM-DD.json`
- **Cumulative Dataset:** `data/asteroids.csv`
- **All-Time Records:** `data/records.json`
- **Dashboard Manifest:** `data/index.json`
- **Interactive Dashboard:** `docs/` (deployed automatically to GitHub Pages via `.github/workflows/deploy-mission-control.yml`)

## Configuring Your Free `NASA_API_KEY` (3 Steps)

By default, NEO Sentinel falls back to NASA's `DEMO_KEY`, which is rate-limited on shared GitHub Actions runners. To guarantee reliable daily scans:

1. Request a free API key at [https://api.nasa.gov/](https://api.nasa.gov/) (instant delivery).
2. In your GitHub repository, go to **Settings → Secrets and variables → Actions → New repository secret**.
3. Create a secret named `NASA_API_KEY` with your key value.

## Local Execution & Testing

```bash
# Run the full unit test suite (zero network required)
PYTHONPATH=src python3 -m unittest discover -s tests -v

# Run a live scan for today (UTC) or backfill a specific historical date
PYTHONPATH=src python3 -m neo_sentinel.cli --date 2026-12-28
```

## License

The NEO Sentinel source code is released under the [MIT License](./LICENSE).

Close-approach telemetry is public-domain U.S. government data provided by NASA through the [Near-Earth Object Web Service (NeoWs)](https://api.nasa.gov/) and the [JPL Center for Near-Earth Object Studies (CNEOS)](https://cneos.jpl.nasa.gov/). Please retain NASA/JPL attribution when redistributing the dataset.
"""


def _escape_md_cell(text: str) -> str:
    """Escape characters that could break Markdown table structure or links."""
    return (
        text.replace("\r", " ")
        .replace("\n", " ")
        .replace("|", "\\|")
        .replace("[", "\\[")
        .replace("]", "\\]")
        .strip()
    )


def _format_jpl_link(name: str, url: str) -> str:
    safe_name = _escape_md_cell(name)
    safe_url = sanitize_jpl_url(url)
    if safe_url:
        return f"[{safe_name}]({safe_url})"
    return safe_name


def _format_record_row(label: str, entry: RecordEntry | None) -> str:
    if entry is None:
        return f"| **{label}** | — | — | — | — |"
    pha = " ⚠️ PHA" if entry.is_potentially_hazardous else ""
    if entry.unit == "LD":
        metric = f"`{entry.value:.4f} LD` (`{entry.miss_distance_km:,.0f} km`)"
    elif entry.unit == "m":
        metric = f"`{entry.value:,.2f} m` max est."
    else:
        metric = f"`{entry.value:.4f} {entry.unit}`"
    obj_link = _format_jpl_link(entry.name, entry.nasa_jpl_url)
    note = _escape_md_cell(entry.human_scale_note)
    return (
        f"| **{label}** | {obj_link}{pha} | "
        f"{metric} | {note} | `{entry.approach_date_utc}` |"
    )


def render_dynamic_section(
    snapshot: DailySnapshot,
    records: AllTimeRecords,
) -> str:
    """Render the Markdown body placed between the NEO_SENTINEL markers."""
    s = snapshot.summary
    threat_emoji = {
        "NOMINAL": "🟢",
        "ELEVATED": "🟡",
        "CRITICAL": "🔴",
    }.get(s.threat_level, "⚪")

    lines: list[str] = [
        f"## Daily Orbital Status — `{snapshot.date_utc}` (UTC)",
        "",
        f"> **{threat_emoji} Threat Level: `{s.threat_level}`** · "
        f"**{s.total_count}** Near-Earth Objects tracked · "
        f"**{s.pha_count}** Potentially Hazardous (PHA) · "
        f"**{s.sentry_count}** Sentry-monitored · "
        f"Updated `{snapshot.generated_at_utc}`",
        "",
        f"![NEO Sentinel Orbital Proximity Radar ({snapshot.date_utc})](./assets/radar-today.svg)",
        "",
        "### Today's Close Approaches (Exact NASA Telemetry + Human-Scale Context)",
        "",
    ]

    if not snapshot.objects:
        lines.append("*No close approaches reported by NASA NeoWs for this UTC date.*")
    else:
        lines.extend(
            [
                "| Object (JPL) | Flags | Miss Distance (LD / km / AU) | Est. Diameter (m) | Relative Velocity | Mag (H) | Approach (UTC) | Human-Scale Context |",
                "| :--- | :---: | :--- | :--- | :--- | :---: | :---: | :--- |",
            ]
        )
        for obs in snapshot.objects:
            flags_parts: list[str] = []
            if obs.is_potentially_hazardous:
                flags_parts.append("🔴 PHA")
            if obs.is_sentry_object:
                flags_parts.append("🛰️ Sentry")
            flags = " ".join(flags_parts) if flags_parts else "🟢 NEO"

            dist_cell = (
                f"**{obs.miss_distance_ld:.2f} LD**<br>"
                f"`{obs.miss_distance_km:,.0f} km` · `{obs.miss_distance_au:.5f} AU`"
            )
            diam_cell = (
                f"`{obs.estimated_diameter_min_m:.1f}–{obs.estimated_diameter_max_m:.1f} m`<br>"
                f"(avg `{obs.estimated_diameter_avg_m:.1f} m`)"
            )
            vel_cell = (
                f"`{obs.relative_velocity_km_s:.2f} km/s`<br>"
                f"`{obs.relative_velocity_km_h:,.0f} km/h` · `Mach {obs.relative_velocity_mach:.1f}`"
            )
            mag_cell = (
                f"`{obs.absolute_magnitude_h:.2f}`"
                if obs.absolute_magnitude_h is not None
                else "—"
            )
            human_cell = _escape_md_cell(
                f"{obs.human_scale.diameter_comparison}; "
                f"{obs.human_scale.distance_comparison}"
            )
            obj_link = _format_jpl_link(obs.name, obs.nasa_jpl_url)
            lines.append(
                f"| {obj_link} | {flags} | {dist_cell} | "
                f"{diam_cell} | {vel_cell} | {mag_cell} | "
                f"`{obs.close_approach_datetime_utc}` | {human_cell} |"
            )

    lines.extend(
        [
            "",
            "### All-Time Hall of Fame",
            "",
            f"*Cumulative stats across **{records.total_days_tracked}** day(s), "
            f"**{records.total_observations}** observations, and "
            f"**{records.total_unique_objects}** unique NEOs "
            f"(**{records.total_pha_observations}** PHA passes).*",
            "",
            "| Record | Object (JPL) | Exact NASA Value | Human-Scale Context | Date (UTC) |",
            "| :--- | :--- | :--- | :--- | :---: |",
            _format_record_row("Closest Approach", records.closest_approach),
            _format_record_row("Closest PHA", records.closest_pha),
            _format_record_row("Largest Diameter", records.largest_diameter),
            _format_record_row("Fastest Velocity", records.fastest_velocity),
        ]
    )

    return "\n".join(lines)


def update_readme(
    readme_path: Path,
    snapshot: DailySnapshot,
    records: AllTimeRecords,
) -> Path:
    """Update README.md strictly between NEO_SENTINEL markers."""
    existing = (
        readme_path.read_text(encoding="utf-8")
        if readme_path.exists()
        else STATIC_README_TEMPLATE
    )

    start_idx = existing.find(README_START_MARKER)
    end_idx = existing.find(README_END_MARKER)
    if start_idx == -1 or end_idx == -1 or end_idx < start_idx:
        raise ValueError(
            f"README at {readme_path} is missing valid {README_START_MARKER} / "
            f"{README_END_MARKER} markers."
        )

    dynamic_block = render_dynamic_section(snapshot, records)
    before = existing[: start_idx + len(README_START_MARKER)]
    after = existing[end_idx:]
    updated = f"{before}\n{dynamic_block}\n{after}"
    _atomic_write_text(readme_path, updated)
    return readme_path
