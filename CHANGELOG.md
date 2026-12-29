# Changelog

All notable changes to NEO Sentinel are documented in this file.

## [v1.0.0] — 2026-12-28

First public release of NEO Sentinel, an automated NASA near-Earth asteroid tracker.

- Daily GitHub Actions scan of the NASA NeoWs close-approach feed, with optional `NASA_API_KEY` support and `DEMO_KEY` fallback.
- Cumulative, idempotent dataset published as daily JSON snapshots, `data/asteroids.csv`, `data/records.json`, and `data/index.json`.
- Self-contained README orbital radar SVG, regenerated on every scan and aligned with the Mission Control visual identity.
- Interactive Mission Control dashboard on GitHub Pages, redesigned to the Figma dark observatory system with logarithmic radar, telemetry inspector, catalog filters, and Hall of Fame.
- Deduplicated GitHub Issue alerts for critical close approaches: any object inside 1.0 LD, or a Potentially Hazardous Asteroid inside 5.0 LD.
- MIT license for the project source code. NASA NeoWs and JPL CNEOS telemetry remain public-domain U.S. government data and should be attributed to NASA.
