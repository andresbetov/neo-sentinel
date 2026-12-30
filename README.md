# NEO Sentinel — Automated NASA Asteroid Proximity Monitor

[![Daily Orbit Scan](https://github.com/andresbetov/neo-sentinel/actions/workflows/daily-orbit-scan.yml/badge.svg)](https://github.com/andresbetov/neo-sentinel/actions/workflows/daily-orbit-scan.yml)
[![Deploy Mission Control Dashboard](https://github.com/andresbetov/neo-sentinel/actions/workflows/deploy-mission-control.yml/badge.svg)](https://github.com/andresbetov/neo-sentinel/actions/workflows/deploy-mission-control.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-34D399.svg)](./LICENSE)
[![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Live-38BDF8.svg)](https://andresbetov.github.io/neo-sentinel/)
[![Data: NASA NeoWs](https://img.shields.io/badge/Data-NASA%20NeoWs-0B3D91.svg)](https://api.nasa.gov/)

**NEO Sentinel** is an automated orbital telemetry pipeline powered by **GitHub Actions** and the **NASA NeoWs (Near-Earth Object Web Service)** API. Every day at **12:00 UTC (07:00 America/Bogota)**, it fetches every asteroid making a close approach to Earth, archives exact NASA technical telemetry alongside human-scale comparisons, regenerates a logarithmic dark-mode SVG radar, updates the All-Time Hall of Fame, deploys the interactive **Mission Control** dashboard to GitHub Pages, and opens deduplicated GitHub Issue alerts for critical close approaches.

<!-- NEO_SENTINEL:START -->
## Daily Orbital Status — `2026-12-30` (UTC)

> **🟡 Threat Level: `ELEVATED`** · **2** Near-Earth Objects tracked · **1** Potentially Hazardous (PHA) · **0** Sentry-monitored · Updated `2026-12-30T18:47:11Z`

![NEO Sentinel Orbital Proximity Radar (2026-12-30)](./assets/radar-today.svg)

### Today's Close Approaches (Exact NASA Telemetry + Human-Scale Context)

| Object (JPL) | Flags | Miss Distance (LD / km / AU) | Est. Diameter (m) | Relative Velocity | Mag (H) | Approach (UTC) | Human-Scale Context |
| :--- | :---: | :--- | :--- | :--- | :---: | :---: | :--- |
| [5693 (1993 EA)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=2005693) | 🔴 PHA | **20.64 LD**<br>`7,939,188 km` · `0.05307 AU` | `1171.0–2618.4 m`<br>(avg `1894.7 m`) | `17.22 km/s`<br>`61,990 km/h` · `Mach 50.2` | `16.78` | `2026-12-30T10:21:00Z` | ~2.3x Burj Khalifa; 20.64x Earth-Moon distance |
| [(2016 AG65)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3739390) | 🟢 NEO | **114.37 LD**<br>`43,982,562 km` · `0.29401 AU` | `55.5–124.2 m`<br>(avg `89.9 m`) | `3.28 km/s`<br>`11,792 km/h` · `Mach 9.6` | `23.40` | `2026-12-30T14:25:00Z` | ~1.3x Boeing 747 length; 114.37x Earth-Moon distance |

### All-Time Hall of Fame

*Cumulative stats across **4** day(s), **18** observations, and **18** unique NEOs (**1** PHA passes).*

| Record | Object (JPL) | Exact NASA Value | Human-Scale Context | Date (UTC) |
| :--- | :--- | :--- | :--- | :---: |
| **Closest Approach** | [5693 (1993 EA)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=2005693) ⚠️ PHA | `20.6443 LD` (`7,939,188 km`) | 20.64x Earth-Moon distance | `2026-12-30` |
| **Closest PHA** | [5693 (1993 EA)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=2005693) ⚠️ PHA | `20.6443 LD` (`7,939,188 km`) | 20.64x Earth-Moon distance | `2026-12-30` |
| **Largest Diameter** | [5693 (1993 EA)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=2005693) ⚠️ PHA | `2,618.42 m` max est. | ~2.3x Burj Khalifa | `2026-12-30` |
| **Fastest Velocity** | [(2018 YC2)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3837511) | `41.5105 km/s` | Mach 121.0 (~60x Concorde) | `2026-12-28` |
<!-- NEO_SENTINEL:END -->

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
