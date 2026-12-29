# NEO Sentinel — Automated NASA Asteroid Proximity Monitor

[![Daily Orbit Scan](https://github.com/andresbetov/neo-sentinel/actions/workflows/daily-orbit-scan.yml/badge.svg)](https://github.com/andresbetov/neo-sentinel/actions/workflows/daily-orbit-scan.yml)
[![Deploy Mission Control Dashboard](https://github.com/andresbetov/neo-sentinel/actions/workflows/deploy-mission-control.yml/badge.svg)](https://github.com/andresbetov/neo-sentinel/actions/workflows/deploy-mission-control.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-34D399.svg)](./LICENSE)
[![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Live-38BDF8.svg)](https://andresbetov.github.io/neo-sentinel/)
[![Data: NASA NeoWs](https://img.shields.io/badge/Data-NASA%20NeoWs-0B3D91.svg)](https://api.nasa.gov/)

**NEO Sentinel** is an automated orbital telemetry pipeline powered by **GitHub Actions** and the **NASA NeoWs (Near-Earth Object Web Service)** API. Every day at **12:00 UTC (07:00 America/Bogota)**, it fetches every asteroid making a close approach to Earth, archives exact NASA technical telemetry alongside human-scale comparisons, regenerates a logarithmic dark-mode SVG radar, updates the All-Time Hall of Fame, deploys the interactive **Mission Control** dashboard to GitHub Pages, and opens deduplicated GitHub Issue alerts for critical close approaches.

<!-- NEO_SENTINEL:START -->
## Daily Orbital Status — `2026-12-28` (UTC)

> **🟢 Threat Level: `NOMINAL`** · **7** Near-Earth Objects tracked · **0** Potentially Hazardous (PHA) · **0** Sentry-monitored · Updated `2026-12-28T15:30:27Z`

![NEO Sentinel Orbital Proximity Radar (2026-12-28)](./assets/radar-today.svg)

### Today's Close Approaches (Exact NASA Telemetry + Human-Scale Context)

| Object (JPL) | Flags | Miss Distance (LD / km / AU) | Est. Diameter (m) | Relative Velocity | Mag (H) | Approach (UTC) | Human-Scale Context |
| :--- | :---: | :--- | :--- | :--- | :---: | :---: | :--- |
| [(2015 XN)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3735628) | 🟢 NEO | **51.04 LD**<br>`19,628,957 km` · `0.13121 AU` | `40.2–90.0 m`<br>(avg `65.1 m`) | `4.64 km/s`<br>`16,690 km/h` · `Mach 13.5` | `24.10` | `2026-12-28T00:45:00Z` | ~0.9x Boeing 747 length; 51.04x Earth-Moon distance |
| [(2020 AM)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3972413) | 🟢 NEO | **66.12 LD**<br>`25,429,328 km` · `0.16998 AU` | `30.5–68.2 m`<br>(avg `49.4 m`) | `2.83 km/s`<br>`10,181 km/h` · `Mach 8.2` | `24.70` | `2026-12-28T11:37:00Z` | ~0.7x Boeing 747 length; 66.12x Earth-Moon distance |
| [(2018 YC2)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3837511) | 🟢 NEO | **66.27 LD**<br>`25,486,312 km` · `0.17036 AU` | `76.7–171.4 m`<br>(avg `124.0 m`) | `41.51 km/s`<br>`149,438 km/h` · `Mach 121.0` | `22.70` | `2026-12-28T05:06:00Z` | ~1.2x football pitch; 66.27x Earth-Moon distance |
| [(2019 UT9)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3884027) | 🟢 NEO | **102.39 LD**<br>`39,377,797 km` · `0.26322 AU` | `518.3–1158.9 m`<br>(avg `838.6 m`) | `18.97 km/s`<br>`68,287 km/h` · `Mach 55.3` | `18.55` | `2026-12-28T19:49:00Z` | ~1.0x Burj Khalifa; 102.39x Earth-Moon distance |
| [(2015 PP291)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3726386) | 🟢 NEO | **145.15 LD**<br>`55,820,658 km` · `0.37314 AU` | `584.2–1306.3 m`<br>(avg `945.2 m`) | `21.38 km/s`<br>`76,966 km/h` · `Mach 62.3` | `18.29` | `2026-12-28T14:54:00Z` | ~1.1x Burj Khalifa; 145.15x Earth-Moon distance |
| [(2008 FS6)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3407677) | 🟢 NEO | **176.16 LD**<br>`67,747,418 km` · `0.45286 AU` | `88.4–197.7 m`<br>(avg `143.1 m`) | `6.71 km/s`<br>`24,153 km/h` · `Mach 19.6` | `22.39` | `2026-12-28T22:14:00Z` | ~1.4x football pitch; 176.16x Earth-Moon distance |
| [(2009 SW171)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3469644) | 🟢 NEO | **190.67 LD**<br>`73,327,704 km` · `0.49017 AU` | `16.0–35.8 m`<br>(avg `25.9 m`) | `7.22 km/s`<br>`25,999 km/h` · `Mach 21.1` | `26.10` | `2026-12-28T01:24:00Z` | ~2.2x city bus; 190.67x Earth-Moon distance |

### All-Time Hall of Fame

*Cumulative stats across **2** day(s), **13** observations, and **13** unique NEOs (**0** PHA passes).*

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
