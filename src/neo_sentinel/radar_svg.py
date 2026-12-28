"""Pure-Python dark-mode Mission Control SVG orbital radar generator."""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
from xml.sax.saxutils import escape

from neo_sentinel.models import AsteroidObservation, DailySnapshot
from neo_sentinel.storage import _atomic_write_text

# Canvas dimensions and radar geometry
_WIDTH = 960
_HEIGHT = 580
_CX = 295.0
_CY = 308.0
_R_MIN = 22.0
_R_MAX = 222.0
_SCALE_MAX_LD = 100.0

# Safe bounding box for radar object labels (left of telemetry panel at x=572)
_LABEL_MIN_X = 18.0
_LABEL_MAX_X = 560.0
_LABEL_MIN_Y = 84.0
_LABEL_MAX_Y = 534.0
_CHAR_WIDTH_PX = 5.8

_RING_LDS: tuple[tuple[float, str], ...] = (
    (1.0, "1 LD · MOON"),
    (5.0, "5 LD"),
    (15.0, "15 LD"),
    (50.0, "50 LD"),
    (100.0, "100+ LD"),
)


def _ld_to_radius(ld: float) -> float:
    """Map miss distance in Lunar Distances onto a logarithmic radial scale."""
    clamped = max(0.0, min(ld, _SCALE_MAX_LD))
    fraction = math.log10(1.0 + clamped) / math.log10(1.0 + _SCALE_MAX_LD)
    return _R_MIN + (_R_MAX - _R_MIN) * fraction


def _deterministic_angle(neo_reference_id: str) -> float:
    """Derive a stable polar angle (radians) from the NASA reference ID."""
    digest = hashlib.sha256(neo_reference_id.encode("utf-8")).digest()
    raw_int = int.from_bytes(digest[:4], "big")
    return (raw_int / 0xFFFFFFFF) * 2.0 * math.pi


def _diameter_to_dot_radius(max_diameter_m: float) -> float:
    """Scale asteroid marker size logarithmically from estimated max diameter."""
    clamped = max(1.0, min(max_diameter_m, 5000.0))
    norm = math.log10(clamped) / math.log10(5000.0)
    return round(3.6 + norm * 7.2, 2)


def _threat_colors(level: str) -> tuple[str, str, str]:
    """Return (bg, border, text) colors for a threat level badge."""
    if level == "CRITICAL":
        return ("#3b0d17", "#f43f5e", "#fda4af")
    if level == "ELEVATED":
        return ("#382508", "#f59e0b", "#fcd34d")
    return ("#062c22", "#10b981", "#6ee7b7")


def _short_name(name: str, max_len: int = 18) -> str:
    cleaned = name.strip().strip("()")
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1] + "…"


def _place_label(
    x: float,
    y: float,
    dot_r: float,
    tag: str,
    placed_boxes: list[tuple[float, float, float]],
) -> tuple[float, float, str]:
    """Compute non-overlapping, viewBox-bounded label coordinates."""
    est_w = len(tag) * _CHAR_WIDTH_PX + 4.0
    offset = dot_r + 6.0

    if x >= _CX:
        if x + offset + est_w <= _LABEL_MAX_X:
            anchor = "start"
            lx = x + offset
        else:
            anchor = "end"
            lx = x - offset
    else:
        if x - offset - est_w >= _LABEL_MIN_X:
            anchor = "end"
            lx = x - offset
        else:
            anchor = "start"
            lx = x + offset

    if anchor == "start":
        lx = max(_LABEL_MIN_X, min(_LABEL_MAX_X - est_w, lx))
        x0, x1 = lx, lx + est_w
    else:
        lx = max(_LABEL_MIN_X + est_w, min(_LABEL_MAX_X, lx))
        x0, x1 = lx - est_w, lx

    ly = max(_LABEL_MIN_Y, min(_LABEL_MAX_Y, y - 4.0))

    # Resolve vertical collisions against already-placed labels with horizontal overlap
    for _ in range(12):
        conflict = next(
            (
                (bx0, bx1, by)
                for (bx0, bx1, by) in placed_boxes
                if not (x1 < bx0 - 4.0 or x0 > bx1 + 4.0) and abs(ly - by) < 15.0
            ),
            None,
        )
        if conflict is None:
            break
        _, _, by = conflict
        candidate_down = by + 15.0
        if candidate_down <= _LABEL_MAX_Y:
            ly = candidate_down
        else:
            ly = max(_LABEL_MIN_Y, by - 15.0)
            break

    placed_boxes.append((x0, x1, ly))
    return lx, ly, anchor


def render_radar_svg(snapshot: DailySnapshot) -> str:
    """Render a valid dark-mode Mission Control SVG radar for a DailySnapshot."""
    summary = snapshot.summary
    badge_bg, badge_stroke, badge_fg = _threat_colors(summary.threat_level)

    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_WIDTH} {_HEIGHT}" '
        f'width="{_WIDTH}" height="{_HEIGHT}" role="img" '
        f'aria-label="NEO Sentinel Orbital Proximity Radar for {escape(snapshot.date_utc)}">',
        "  <defs>",
        '    <radialGradient id="spaceBg" cx="31%" cy="52%" r="72%">',
        '      <stop offset="0%" stop-color="#0d1b2e"/>',
        '      <stop offset="55%" stop-color="#070e1c"/>',
        '      <stop offset="100%" stop-color="#04070f"/>',
        "    </radialGradient>",
        '    <radialGradient id="earthGrad" cx="35%" cy="35%" r="70%">',
        '      <stop offset="0%" stop-color="#7dd3fc"/>',
        '      <stop offset="50%" stop-color="#0284c7"/>',
        '      <stop offset="100%" stop-color="#082f49"/>',
        "    </radialGradient>",
        '    <radialGradient id="earthGlow" cx="50%" cy="50%" r="50%">',
        '      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.45"/>',
        '      <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>',
        "    </radialGradient>",
        '    <radialGradient id="phaGlow" cx="50%" cy="50%" r="50%">',
        '      <stop offset="0%" stop-color="#f43f5e" stop-opacity="0.55"/>',
        '      <stop offset="100%" stop-color="#f43f5e" stop-opacity="0"/>',
        "    </radialGradient>",
        '    <linearGradient id="panelGrad" x1="0%" y1="0%" x2="0%" y2="100%">',
        '      <stop offset="0%" stop-color="#0f172a" stop-opacity="0.92"/>',
        '      <stop offset="100%" stop-color="#090f1d" stop-opacity="0.96"/>',
        "    </linearGradient>",
        "  </defs>",
        "",
        "  <!-- Deep-space backdrop -->",
        f'  <rect width="{_WIDTH}" height="{_HEIGHT}" rx="14" fill="url(#spaceBg)" '
        f'stroke="#1e293b" stroke-width="1.5"/>',
        "",
        "  <!-- Header bar -->",
        '  <g font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace">',
        '    <text x="28" y="34" fill="#38bdf8" font-size="13" font-weight="700" '
        'letter-spacing="2.2">NEO SENTINEL // ORBITAL PROXIMITY RADAR</text>',
        f'    <text x="28" y="54" fill="#94a3b8" font-size="11">UTC DATE: '
        f'{escape(snapshot.date_utc)}  ·  LOGARITHMIC LUNAR DISTANCE SCALE (LD)</text>',
        f'    <rect x="786" y="18" width="146" height="28" rx="14" fill="{badge_bg}" '
        f'stroke="{badge_stroke}" stroke-width="1.2"/>',
        f'    <text x="859" y="36" fill="{badge_fg}" font-size="11.5" font-weight="700" '
        f'text-anchor="middle" letter-spacing="1.4">STATUS: {escape(summary.threat_level)}</text>',
        "  </g>",
        '  <line x1="24" y1="68" x2="936" y2="68" stroke="#1e293b" stroke-width="1"/>',
        "",
        "  <!-- Radar scope grid and logarithmic distance rings -->",
        '  <g id="radar-grid">',
        f'    <line x1="{_CX - _R_MAX - 6:.1f}" y1="{_CY:.1f}" '
        f'x2="{_CX + _R_MAX + 6:.1f}" y2="{_CY:.1f}" '
        f'stroke="#1e293b" stroke-width="1" stroke-dasharray="3 5"/>',
        f'    <line x1="{_CX:.1f}" y1="{_CY - _R_MAX - 6:.1f}" '
        f'x2="{_CX:.1f}" y2="{_CY + _R_MAX + 6:.1f}" '
        f'stroke="#1e293b" stroke-width="1" stroke-dasharray="3 5"/>',
    ]

    for ring_ld, ring_label in _RING_LDS:
        radius = _ld_to_radius(ring_ld)
        is_moon = ring_ld == 1.0
        stroke = "#38bdf8" if is_moon else "#1e3a5f"
        opacity = "0.65" if is_moon else "0.55"
        dash = ' stroke-dasharray="5 4"' if is_moon else ""
        stroke_w = "1.3" if is_moon else "1.0"
        lines.append(
            f'    <circle cx="{_CX:.1f}" cy="{_CY:.1f}" r="{radius:.1f}" fill="none" '
            f'stroke="{stroke}" stroke-opacity="{opacity}" stroke-width="{stroke_w}"{dash}/>'
        )
        label_y = _CY - radius - 4.0
        label_color = "#7dd3fc" if is_moon else "#64748b"
        lines.append(
            f'    <text x="{_CX + 5:.1f}" y="{label_y:.1f}" fill="{label_color}" '
            f'font-family="ui-monospace, SFMono-Regular, Menlo, monospace" '
            f'font-size="9.5">{escape(ring_label)}</text>'
        )

    lines.extend(
        [
            "    <!-- Earth at center -->",
            f'    <circle cx="{_CX:.1f}" cy="{_CY:.1f}" r="22" fill="url(#earthGlow)"/>',
            f'    <circle cx="{_CX:.1f}" cy="{_CY:.1f}" r="10.5" fill="url(#earthGrad)" '
            f'stroke="#bae6fd" stroke-width="1"/>',
            f'    <text x="{_CX:.1f}" y="{_CY + 23:.1f}" fill="#bae6fd" '
            f'font-family="ui-monospace, SFMono-Regular, Menlo, monospace" '
            f'font-size="9" font-weight="700" text-anchor="middle">EARTH</text>',
            "  </g>",
            "",
            "  <!-- Plotted Near-Earth Objects -->",
            '  <g id="neo-objects">',
        ]
    )

    # Select up to 6 priority objects to label (all PHAs + closest approaches)
    labeled_ids: set[str] = set()
    for obs in snapshot.objects:
        if obs.is_potentially_hazardous and len(labeled_ids) < 6:
            labeled_ids.add(obs.neo_reference_id)
    for obs in snapshot.objects:
        if len(labeled_ids) >= 6:
            break
        labeled_ids.add(obs.neo_reference_id)

    placed_boxes: list[tuple[float, float, float]] = []

    for obs in snapshot.objects:
        radius = _ld_to_radius(obs.miss_distance_ld)
        angle = _deterministic_angle(obs.neo_reference_id)
        x = _CX + radius * math.cos(angle)
        y = _CY + radius * math.sin(angle)
        dot_r = _diameter_to_dot_radius(obs.estimated_diameter_max_m)

        is_sub_lunar = obs.miss_distance_ld < 1.0
        if obs.is_potentially_hazardous:
            fill = "#f43f5e"
            stroke = "#fecdd3"
        elif is_sub_lunar:
            fill = "#f59e0b"
            stroke = "#fef3c7"
        else:
            fill = "#38bdf8"
            stroke = "#e0f2fe"

        tooltip = (
            f"{obs.name} | {obs.miss_distance_ld:.2f} LD ({obs.miss_distance_km:,.0f} km) | "
            f"{obs.estimated_diameter_min_m:.1f}-{obs.estimated_diameter_max_m:.1f} m | "
            f"{obs.relative_velocity_km_s:.2f} km/s"
        )
        lines.append("    <g>")
        lines.append(f"      <title>{escape(tooltip)}</title>")
        if obs.is_potentially_hazardous:
            lines.append(
                f'      <circle cx="{x:.1f}" cy="{y:.1f}" r="{dot_r + 8:.1f}" '
                f'fill="url(#phaGlow)"/>'
            )
            lines.append(
                f'      <circle cx="{x:.1f}" cy="{y:.1f}" r="{dot_r + 4.5:.1f}" '
                f'fill="none" stroke="#fb7185" stroke-width="1.1" '
                f'stroke-dasharray="2.5 2"/>'
            )
        lines.append(
            f'      <circle cx="{x:.1f}" cy="{y:.1f}" r="{dot_r:.1f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.1"/>'
        )

        if obs.neo_reference_id in labeled_ids:
            tag = f"{_short_name(obs.name, 14)} ({obs.miss_distance_ld:.1f} LD)"
            lx, ly, anchor = _place_label(x, y, dot_r, tag, placed_boxes)
            label_color = "#fda4af" if obs.is_potentially_hazardous else "#cbd5e1"
            lines.append(
                f'      <text x="{lx:.1f}" y="{ly:.1f}" fill="{label_color}" '
                f'text-anchor="{anchor}" '
                f'font-family="ui-monospace, SFMono-Regular, Menlo, monospace" '
                f'font-size="9.5">{escape(tag)}</text>'
            )
        lines.append("    </g>")

    lines.append("  </g>")
    lines.append("")

    # Right-hand Mission Control telemetry panel
    closest_ld_str = (
        f"{summary.closest_approach_ld:.2f} LD"
        if summary.closest_approach_ld is not None
        else "—"
    )
    closest_km_str = (
        f"{summary.closest_approach_km:,.0f} km"
        if summary.closest_approach_km is not None
        else "No approaches"
    )
    largest_str = (
        f"{summary.largest_diameter_max_m:,.1f} m"
        if summary.largest_diameter_max_m is not None
        else "—"
    )
    fastest_str = (
        f"{summary.fastest_velocity_km_s:.2f} km/s"
        if summary.fastest_velocity_km_s is not None
        else "—"
    )

    lines.extend(
        [
            "  <!-- Right telemetry panel -->",
            '  <g id="telemetry-panel">',
            '    <rect x="572" y="84" width="360" height="446" rx="10" '
            'fill="url(#panelGrad)" stroke="#1e293b" stroke-width="1.2"/>',
            '    <text x="590" y="110" fill="#94a3b8" '
            'font-family="ui-monospace, SFMono-Regular, Menlo, monospace" '
            'font-size="11" font-weight="700" letter-spacing="1.6">DAILY TELEMETRY</text>',
            '    <line x1="590" y1="120" x2="914" y2="120" stroke="#1e293b" stroke-width="1"/>',
            "",
            "    <!-- 4 KPI tiles -->",
            '    <rect x="590" y="132" width="156" height="62" rx="7" fill="#0b1324" stroke="#1e293b"/>',
            '    <text x="602" y="150" fill="#64748b" font-family="ui-monospace, monospace" font-size="9.5">OBJECTS TRACKED</text>',
            f'    <text x="602" y="180" fill="#f8fafc" font-family="ui-monospace, monospace" font-size="22" font-weight="700">{summary.total_count}</text>',
            "",
            '    <rect x="758" y="132" width="156" height="62" rx="7" fill="#0b1324" stroke="#1e293b"/>',
            '    <text x="770" y="150" fill="#64748b" font-family="ui-monospace, monospace" font-size="9.5">HAZARDOUS (PHA)</text>',
            f'    <text x="770" y="180" fill="{"#fb7185" if summary.pha_count else "#34d399"}" '
            f'font-family="ui-monospace, monospace" font-size="22" font-weight="700">{summary.pha_count}</text>',
            "",
            '    <rect x="590" y="204" width="156" height="64" rx="7" fill="#0b1324" stroke="#1e293b"/>',
            '    <text x="602" y="222" fill="#64748b" font-family="ui-monospace, monospace" font-size="9.5">CLOSEST PASS</text>',
            f'    <text x="602" y="246" fill="#38bdf8" font-family="ui-monospace, monospace" font-size="16" font-weight="700">{escape(closest_ld_str)}</text>',
            f'    <text x="602" y="261" fill="#94a3b8" font-family="ui-monospace, monospace" font-size="9">{escape(closest_km_str)}</text>',
            "",
            '    <rect x="758" y="204" width="156" height="64" rx="7" fill="#0b1324" stroke="#1e293b"/>',
            '    <text x="770" y="222" fill="#64748b" font-family="ui-monospace, monospace" font-size="9.5">MAX DIAM / SPEED</text>',
            f'    <text x="770" y="246" fill="#e2e8f0" font-family="ui-monospace, monospace" font-size="15" font-weight="700">{escape(largest_str)}</text>',
            f'    <text x="770" y="261" fill="#94a3b8" font-family="ui-monospace, monospace" font-size="9">Peak {escape(fastest_str)}</text>',
            "",
            '    <text x="590" y="294" fill="#94a3b8" font-family="ui-monospace, monospace" '
            'font-size="10.5" font-weight="700" letter-spacing="1.4">CLOSEST APPROACHES</text>',
            '    <line x1="590" y1="303" x2="914" y2="303" stroke="#1e293b" stroke-width="1"/>',
        ]
    )

    top_objects: list[AsteroidObservation] = snapshot.objects[:5]
    if not top_objects:
        lines.append(
            '    <text x="590" y="330" fill="#64748b" font-family="ui-monospace, monospace" '
            'font-size="11">No close approaches reported for this UTC date.</text>'
        )
    else:
        for idx, obs in enumerate(top_objects):
            row_y = 324 + idx * 38
            dot_color = (
                "#f43f5e"
                if obs.is_potentially_hazardous
                else ("#f59e0b" if obs.miss_distance_ld < 1.0 else "#38bdf8")
            )
            pha_tag = " [PHA]" if obs.is_potentially_hazardous else ""
            lines.extend(
                [
                    f'    <circle cx="596" cy="{row_y - 4}" r="3.5" fill="{dot_color}"/>',
                    f'    <text x="608" y="{row_y}" fill="#f1f5f9" '
                    f'font-family="ui-monospace, monospace" font-size="11" font-weight="700">'
                    f'{escape(_short_name(obs.name, 19))}{escape(pha_tag)}</text>',
                    f'    <text x="914" y="{row_y}" fill="{dot_color}" text-anchor="end" '
                    f'font-family="ui-monospace, monospace" font-size="11" font-weight="700">'
                    f'{obs.miss_distance_ld:.2f} LD</text>',
                    f'    <text x="608" y="{row_y + 14}" fill="#94a3b8" '
                    f'font-family="ui-monospace, monospace" font-size="9.5">'
                    f'{obs.estimated_diameter_min_m:.0f}-{obs.estimated_diameter_max_m:.0f} m · '
                    f'{obs.relative_velocity_km_s:.2f} km/s (Mach {obs.relative_velocity_mach:.0f})</text>',
                ]
            )

    lines.extend(
        [
            "  </g>",
            "",
            "  <!-- Footer legend -->",
            '  <g font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10" fill="#94a3b8">',
            '    <circle cx="34" cy="554" r="5" fill="#0284c7" stroke="#bae6fd" stroke-width="1"/>',
            '    <text x="46" y="558">Earth</text>',
            '    <circle cx="110" cy="554" r="4.5" fill="#38bdf8" stroke="#e0f2fe" stroke-width="1"/>',
            '    <text x="122" y="558">Standard NEO</text>',
            '    <circle cx="228" cy="554" r="4.5" fill="#f43f5e" stroke="#fecdd3" stroke-width="1"/>',
            '    <circle cx="228" cy="554" r="8" fill="none" stroke="#fb7185" stroke-width="1" stroke-dasharray="2 2"/>',
            '    <text x="242" y="558">Potentially Hazardous (PHA)</text>',
            '    <circle cx="432" cy="554" r="4.5" fill="#f59e0b" stroke="#fef3c7" stroke-width="1"/>',
            '    <text x="444" y="558">&lt; 1 LD Sub-Lunar</text>',
            '    <text x="932" y="558" text-anchor="end" fill="#64748b">Dot radius ∝ diameter · Source: NASA NeoWs</text>',
            "  </g>",
            "</svg>",
            "",
        ]
    )

    return "\n".join(lines)


def write_radar_svg(snapshot: DailySnapshot, output_path: Path) -> Path:
    """Render and atomically write assets/radar-today.svg."""
    svg_text = render_radar_svg(snapshot)
    _atomic_write_text(output_path, svg_text)
    return output_path
