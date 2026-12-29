# NEO Sentinel — Automated NASA Asteroid Proximity Monitor

[![Daily Orbit Scan](https://github.com/andresbetov/neo-sentinel/actions/workflows/daily-orbit-scan.yml/badge.svg)](https://github.com/andresbetov/neo-sentinel/actions/workflows/daily-orbit-scan.yml)
[![Deploy Mission Control Dashboard](https://github.com/andresbetov/neo-sentinel/actions/workflows/deploy-mission-control.yml/badge.svg)](https://github.com/andresbetov/neo-sentinel/actions/workflows/deploy-mission-control.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-34D399.svg)](./LICENSE)
[![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Live-38BDF8.svg)](https://andresbetov.github.io/neo-sentinel/)
[![Data: NASA NeoWs](https://img.shields.io/badge/Data-NASA%20NeoWs-0B3D91.svg)](https://api.nasa.gov/)

**NEO Sentinel** is an automated orbital telemetry pipeline powered by **GitHub Actions** and the **NASA NeoWs (Near-Earth Object Web Service)** API. Every day at **12:00 UTC (07:00 America/Bogota)**, it fetches every asteroid making a close approach to Earth, archives exact NASA technical telemetry alongside human-scale comparisons, regenerates a logarithmic dark-mode SVG radar, updates the All-Time Hall of Fame, deploys the interactive **Mission Control** dashboard to GitHub Pages, and opens deduplicated GitHub Issue alerts for critical close approaches.

<!-- NEO_SENTINEL:START -->
## Daily Orbital Status — `2026-12-29` (UTC)

> **🟢 Threat Level: `NOMINAL`** · **3** Near-Earth Objects tracked · **0** Potentially Hazardous (PHA) · **0** Sentry-monitored · Updated `2026-12-29T19:17:22Z`

![NEO Sentinel Orbital Proximity Radar (2026-12-29)](./assets/radar-today.svg)

### Today's Close Approaches (Exact NASA Telemetry + Human-Scale Context)

| Object (JPL) | Flags | Miss Distance (LD / km / AU) | Est. Diameter (m) | Relative Velocity | Mag (H) | Approach (UTC) | Human-Scale Context |
| :--- | :---: | :--- | :--- | :--- | :---: | :---: | :--- |
| [(2004 EU22)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3177201) | 🟢 NEO | **114.33 LD**<br>`43,967,185 km` · `0.29390 AU` | `43.7–97.7 m`<br>(avg `70.7 m`) | `11.09 km/s`<br>`39,923 km/h` · `Mach 32.3` | `23.92` | `2026-12-29T23:51:00Z` | ~1.0x Boeing 747 length; 114.33x Earth-Moon distance |
| [(2017 TH2)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3785685) | 🟢 NEO | **161.11 LD**<br>`61,958,611 km` · `0.41417 AU` | `4.6–10.3 m`<br>(avg `7.5 m`) | `6.09 km/s`<br>`21,935 km/h` · `Mach 17.8` | `28.80` | `2026-12-29T06:11:00Z` | ~0.6x city bus; 161.11x Earth-Moon distance |
| [(2019 KG2)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3842591) | 🟢 NEO | **185.67 LD**<br>`71,401,543 km` · `0.47729 AU` | `17.6–39.3 m`<br>(avg `28.4 m`) | `23.83 km/s`<br>`85,786 km/h` · `Mach 69.5` | `25.90` | `2026-12-29T11:38:00Z` | ~2.4x city bus; 185.67x Earth-Moon distance |

### All-Time Hall of Fame

*Cumulative stats across **3** day(s), **16** observations, and **16** unique NEOs (**0** PHA passes).*

| Record | Object (JPL) | Exact NASA Value | Human-Scale Context | Date (UTC) |
| :--- | :--- | :--- | :--- | :---: |
| **Closest Approach** | [(2020 AF2)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3976579) | `44.7886 LD` (`17,224,365 km`) | 44.79x Earth-Moon distance | `2026-12-27` |
| **Closest PHA** | — | — | — | — |
| **Largest Diameter** | [(2015 PP291)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3726386) | `1,306.29 m` max est. | ~1.1x Burj Khalifa | `2026-12-28` |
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
