#!/usr/bin/env python3
"""Render the GitHub social preview PNG from a self-contained SVG.

The output is exactly 1280×640 and is written to ``.github/social-preview.png``.
Requires ``rsvg-convert`` (librsvg) on PATH.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

WIDTH = 1280
HEIGHT = 640
SAFE_INSET = 80

SVG = """\
<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="640" viewBox="0 0 1280 640">
  <rect width="1280" height="640" fill="#07090D"/>
  <rect x="24" y="24" width="1232" height="592" rx="18" fill="#0D1117" stroke="#2A313C"/>
  <rect x="48" y="48" width="1184" height="544" rx="14" fill="#05070B"/>

  <!-- Left identity block, kept inside the central safe area -->
  <g font-family="Inter, ui-sans-serif, system-ui, sans-serif">
    <text x="96" y="168" fill="#38BDF8" font-size="15" font-weight="700" letter-spacing="2.4">NASA NEOWS  ·  MISSION CONTROL</text>
    <text x="96" y="236" fill="#EEF2F7" font-size="56" font-weight="700">NEO Sentinel</text>
    <text x="96" y="282" fill="#9BA7B8" font-size="22">Autonomous NASA near-Earth asteroid tracker</text>
  </g>
  <g font-family="JetBrains Mono, ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace">
    <rect x="96" y="322" width="214" height="36" rx="18" fill="#122C29" stroke="#34D399"/>
    <text x="203" y="345" fill="#6EE7B7" font-size="13" font-weight="700" text-anchor="middle">DAILY AUTOMATED SCAN</text>
    <rect x="322" y="322" width="248" height="36" rx="18" fill="#0F2536" stroke="#38BDF8"/>
    <text x="446" y="345" fill="#7DD3FC" font-size="13" font-weight="700" text-anchor="middle">MISSION CONTROL DASHBOARD</text>
    <text x="96" y="404" fill="#738296" font-size="14">Logarithmic orbital radar  ·  Exact NASA telemetry  ·  Close-approach alerts</text>
    <text x="96" y="456" fill="#9BA7B8" font-size="14">github.com/andresbetov/neo-sentinel</text>
    <text x="96" y="482" fill="#738296" font-size="13">Data: NASA NeoWs / JPL CNEOS</text>
  </g>

  <!-- Stylized radar -->
  <g transform="translate(930 320)">
    <circle cx="0" cy="0" r="188" fill="none" stroke="#343C48" stroke-width="1.4"/>
    <circle cx="0" cy="0" r="154" fill="none" stroke="#2A313C"/>
    <circle cx="0" cy="0" r="118" fill="none" stroke="#2A313C"/>
    <circle cx="0" cy="0" r="82" fill="none" stroke="#2A313C"/>
    <circle cx="0" cy="0" r="46" fill="none" stroke="#38BDF8" stroke-opacity="0.7" stroke-width="1.4" stroke-dasharray="5 4"/>
    <line x1="-196" y1="0" x2="196" y2="0" stroke="#161B22"/>
    <line x1="0" y1="-196" x2="0" y2="196" stroke="#161B22"/>
    <circle cx="0" cy="0" r="11" fill="#38BDF8" fill-opacity="0.16"/>
    <circle cx="0" cy="0" r="6.5" fill="#0EA5E9" stroke="#BAE6FD" stroke-width="1.3"/>
    <circle cx="0" cy="-46" r="3.4" fill="#CBD5E1"/>
    <circle cx="-78" cy="52" r="6" fill="#34D399" stroke="#EEF2F7" stroke-width="1.4"/>
    <circle cx="-78" cy="52" r="16" fill="#34D399" fill-opacity="0.14" stroke="#34D399" stroke-opacity="0.45"/>
    <circle cx="96" cy="-70" r="5" fill="#34D399"/>
    <circle cx="118" cy="38" r="5" fill="#34D399"/>
    <circle cx="-124" cy="-58" r="5" fill="#34D399"/>
    <polygon points="42,-118 36.4,-108.2 47.6,-108.2" fill="#F87171"/>
    <polygon points="70,92 75.2,95 75.2,101 70,104 64.8,101 64.8,95" fill="#FB923C"/>
    <text x="0" y="28" fill="#7DD3FC" font-family="JetBrains Mono, ui-monospace, monospace" font-size="11" text-anchor="middle">EARTH</text>
    <text x="10" y="-52" fill="#9BA7B8" font-family="JetBrains Mono, ui-monospace, monospace" font-size="10">MOON</text>
    <text x="78" y="-168" fill="#738296" font-family="JetBrains Mono, ui-monospace, monospace" font-size="11">200 LD</text>
  </g>
</svg>
"""


def render(output_png: Path, keep_svg: Path | None = None) -> Path:
    converter = shutil.which("rsvg-convert")
    if converter is None:
        raise SystemExit("rsvg-convert is required to render the social preview PNG.")

    output_png.parent.mkdir(parents=True, exist_ok=True)
    svg_path = keep_svg or output_png.with_suffix(".svg")
    svg_path.write_text(SVG, encoding="utf-8")
    subprocess.run(
        [
            converter,
            "-w",
            str(WIDTH),
            "-h",
            str(HEIGHT),
            "-o",
            str(output_png),
            str(svg_path),
        ],
        check=True,
    )
    if keep_svg is None and svg_path.exists() and svg_path != output_png:
        svg_path.unlink()
    return output_png


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(".github/social-preview.png"),
        help="Destination PNG path (default: .github/social-preview.png)",
    )
    parser.add_argument(
        "--keep-svg",
        type=Path,
        default=None,
        help="Optional path to keep the source SVG used for rendering.",
    )
    args = parser.parse_args(argv)
    render(args.output, keep_svg=args.keep_svg)
    size = args.output.stat().st_size
    print(f"Wrote {args.output} ({size} bytes)")
    if size >= 1_000_000:
        print("Social preview exceeds 1 MB.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
