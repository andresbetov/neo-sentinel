# NEO Sentinel — Automated NASA Asteroid Proximity Monitor

[![Daily Orbit Scan](https://github.com/andresbetov/neo-sentinel/actions/workflows/daily-orbit-scan.yml/badge.svg)](https://github.com/andresbetov/neo-sentinel/actions/workflows/daily-orbit-scan.yml)
[![Deploy Mission Control Dashboard](https://github.com/andresbetov/neo-sentinel/actions/workflows/deploy-mission-control.yml/badge.svg)](https://github.com/andresbetov/neo-sentinel/actions/workflows/deploy-mission-control.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-34D399.svg)](./LICENSE)
[![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Live-38BDF8.svg)](https://andresbetov.github.io/neo-sentinel/)
[![Data: NASA NeoWs](https://img.shields.io/badge/Data-NASA%20NeoWs-0B3D91.svg)](https://api.nasa.gov/)

**NEO Sentinel** is an automated orbital telemetry pipeline powered by **GitHub Actions** and the **NASA NeoWs (Near-Earth Object Web Service)** API. Every day at **12:00 UTC (07:00 America/Bogota)**, it fetches every asteroid making a close approach to Earth, archives exact NASA technical telemetry alongside human-scale comparisons, regenerates a logarithmic dark-mode SVG radar, updates the All-Time Hall of Fame, deploys the interactive **Mission Control** dashboard to GitHub Pages, and opens deduplicated GitHub Issue alerts for critical close approaches.

<!-- NEO_SENTINEL:START -->
## Daily Orbital Status — `2027-01-01` (UTC)

> **🟢 Threat Level: `NOMINAL`** · **11** Near-Earth Objects tracked · **0** Potentially Hazardous (PHA) · **0** Sentry-monitored · Updated `2027-01-01T19:08:51Z`

![NEO Sentinel Orbital Proximity Radar (2027-01-01)](./assets/radar-today.svg)

### Today's Close Approaches (Exact NASA Telemetry + Human-Scale Context)

| Object (JPL) | Flags | Miss Distance (LD / km / AU) | Est. Diameter (m) | Relative Velocity | Mag (H) | Approach (UTC) | Human-Scale Context |
| :--- | :---: | :--- | :--- | :--- | :---: | :---: | :--- |
| [(2008 BX2)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3400310) | 🟢 NEO | **43.16 LD**<br>`16,596,667 km` · `0.11094 AU` | `50.6–113.2 m`<br>(avg `82.0 m`) | `12.69 km/s`<br>`45,686 km/h` · `Mach 37.0` | `23.60` | `2027-01-01T14:34:00Z` | ~1.2x Boeing 747 length; 43.16x Earth-Moon distance |
| [(2004 XO29)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3263540) | 🟢 NEO | **73.91 LD**<br>`28,424,827 km` · `0.19001 AU` | `170.0–380.2 m`<br>(avg `275.1 m`) | `26.68 km/s`<br>`96,062 km/h` · `Mach 77.8` | `20.97` | `2027-01-01T04:16:00Z` | ~0.8x Eiffel Tower; 73.91x Earth-Moon distance |
| [(2013 FZ7)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3633050) | 🟢 NEO | **89.83 LD**<br>`34,546,825 km` · `0.23093 AU` | `69.9–156.3 m`<br>(avg `113.1 m`) | `8.42 km/s`<br>`30,303 km/h` · `Mach 24.5` | `22.90` | `2027-01-01T13:52:00Z` | ~1.1x football pitch; 89.83x Earth-Moon distance |
| [(2007 YN56)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3398649) | 🟢 NEO | **123.36 LD**<br>`47,442,277 km` · `0.31713 AU` | `66.8–149.3 m`<br>(avg `108.0 m`) | `20.64 km/s`<br>`74,296 km/h` · `Mach 60.2` | `23.00` | `2027-01-01T06:21:00Z` | ~1.5x Boeing 747 length; 123.36x Earth-Moon distance |
| [163454 (2002 RN129)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=2163454) | 🟢 NEO | **132.78 LD**<br>`51,061,712 km` · `0.34133 AU` | `400.5–895.5 m`<br>(avg `648.0 m`) | `18.96 km/s`<br>`68,259 km/h` · `Mach 55.3` | `19.11` | `2027-01-01T17:11:00Z` | ~2.0x Eiffel Tower; 132.78x Earth-Moon distance |
| [(2017 EH1)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3770988) | 🟢 NEO | **141.85 LD**<br>`54,551,668 km` · `0.36466 AU` | `58.4–130.6 m`<br>(avg `94.5 m`) | `10.18 km/s`<br>`36,633 km/h` · `Mach 29.7` | `23.29` | `2027-01-01T09:54:00Z` | ~1.3x Boeing 747 length; 141.85x Earth-Moon distance |
| [613397 (2006 FE)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=2613397) | 🟢 NEO | **144.81 LD**<br>`55,690,930 km` · `0.37227 AU` | `231.5–517.6 m`<br>(avg `374.6 m`) | `14.36 km/s`<br>`51,706 km/h` · `Mach 41.9` | `20.30` | `2027-01-01T02:03:00Z` | ~1.1x Eiffel Tower; 144.81x Earth-Moon distance |
| [(2006 FE)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3328554) | 🟢 NEO | **144.81 LD**<br>`55,690,932 km` · `0.37227 AU` | `229.4–512.9 m`<br>(avg `371.1 m`) | `14.36 km/s`<br>`51,706 km/h` · `Mach 41.9` | `20.32` | `2027-01-01T02:03:00Z` | ~1.1x Eiffel Tower; 144.81x Earth-Moon distance |
| [(2019 AJ8)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3837777) | 🟢 NEO | **145.23 LD**<br>`55,852,195 km` · `0.37335 AU` | `59.8–133.7 m`<br>(avg `96.7 m`) | `14.67 km/s`<br>`52,806 km/h` · `Mach 42.8` | `23.24` | `2027-01-01T15:30:00Z` | ~1.4x Boeing 747 length; 145.23x Earth-Moon distance |
| [(2019 WR6)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3905988) | 🟢 NEO | **174.10 LD**<br>`66,951,903 km` · `0.44755 AU` | `132.6–296.5 m`<br>(avg `214.6 m`) | `15.84 km/s`<br>`57,020 km/h` · `Mach 46.2` | `21.51` | `2027-01-01T17:36:00Z` | ~2.0x football pitch; 174.10x Earth-Moon distance |
| [(2015 XV169)](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html#/?sstr=3736411) | 🟢 NEO | **177.35 LD**<br>`68,203,279 km` · `0.45591 AU` | `167.7–375.0 m`<br>(avg `271.4 m`) | `17.93 km/s`<br>`64,532 km/h` · `Mach 52.3` | `21.00` | `2027-01-01T16:47:00Z` | ~0.8x Eiffel Tower; 177.35x Earth-Moon distance |

### All-Time Hall of Fame

*Cumulative stats across **6** day(s), **33** observations, and **33** unique NEOs (**1** PHA passes).*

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
