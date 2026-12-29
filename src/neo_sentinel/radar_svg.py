"""Pure-Python Mission Control SVG orbital radar for the README.

The polar layout matches ``docs/lib/radar.js`` so the same NASA object lands
at the same angle on the GitHub Pages dashboard and in this static SVG.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from neo_sentinel.models import AsteroidObservation, DailySnapshot
from neo_sentinel.storage import _atomic_write_text

# Canvas: self-contained dark card so GitHub light/dark themes stay readable.
_WIDTH = 960
_HEIGHT = 740
_HEADER_H = 62.0
_FOOTER_TOP = 698.0
_CX = 480.0
_CY = 378.0
_R_MAX = 228.0
_GOLDEN_ANGLE = math.pi * (3.0 - math.sqrt(5.0))
_DESKTOP_RINGS: tuple[float, ...] = (1.0, 5.0, 20.0, 50.0, 100.0, 200.0)

_FONT_UI = "Inter, ui-sans-serif, system-ui, sans-serif"
_FONT_MONO = (
    "JetBrains Mono, ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"
)

# Figma Mission Control tokens
_BG_VOID = "#05070B"
_BG_CANVAS = "#07090D"
_BG_SURFACE_1 = "#0D1117"
_BG_SURFACE_2 = "#131922"
_BORDER_DEFAULT = "#2A313C"
_TEXT_PRIMARY = "#EEF2F7"
_TEXT_SECONDARY = "#9BA7B8"
_TEXT_MUTED = "#738296"
_ACCENT = "#38BDF8"
_EARTH_BODY = "#0EA5E9"
_EARTH_STROKE = "#BAE6FD"
_EARTH_LABEL = "#7DD3FC"
_MOON_FILL = "#CBD5E1"
_NOMINAL = "#34D399"
_NOMINAL_TEXT = "#6EE7B7"
_NOMINAL_FILL = "#122C29"
_ELEVATED = "#FBBF24"
_ELEVATED_TEXT = "#FDE68A"
_ELEVATED_FILL = "#2E2919"
_CRITICAL = "#F87171"
_CRITICAL_TEXT = "#FCA5A5"
_CRITICAL_FILL = "#2E1E24"
_PHA = "#FB923C"
_PHA_TEXT = "#FDBA74"
_SENTRY = "#C084FC"
_RING = "#2A313C"
_RING_OUTER = "#343C48"
_CROSSHAIR = "#161B22"
_DIAGONAL = "#12161C"
_CALLOUT_BG = "#131922"
_RING_LABEL_BG = "#05070B"

_CALLOUT_H = 36.0
_CALLOUT_PAD_X = 10.0
_TITLE_SIZE = 11.0
_SUB_SIZE = 10.0


@dataclass(frozen=True)
class _Box:
    x: float
    y: float
    w: float
    h: float


@dataclass
class _Plotted:
    obs: AsteroidObservation
    angle: float
    radius: float
    x: float
    y: float
    threat: str
    color: str


def hash_angle(identifier: str) -> float:
    """FNV-1a 32-bit hash mapped onto [0, 2π), matching docs/lib/data.js."""
    h = 2166136261
    for char in str(identifier):
        h ^= ord(char)
        h = (h * 16777619) & 0xFFFFFFFF
    return (h / 4294967295) * math.pi * 2.0


def assign_radar_angles(
    observations: list[AsteroidObservation],
) -> dict[str, float]:
    """Distribute objects around 360° with the dashboard golden-angle algorithm."""
    ranked = sorted(
        observations,
        key=lambda obs: (obs.miss_distance_ld, str(obs.neo_reference_id)),
    )
    if not ranked:
        return {}
    seed = 0.0
    for obs in ranked:
        ident = obs.neo_reference_id or obs.name
        seed = (seed + hash_angle(ident)) % (math.pi * 2.0)
    angles: dict[str, float] = {}
    for index, obs in enumerate(ranked):
        ident = obs.neo_reference_id or obs.name
        jitter = ((hash_angle(ident) / (math.pi * 2.0)) - 0.5) * 0.18
        angles[obs.neo_reference_id] = (
            seed + index * _GOLDEN_ANGLE + jitter + math.pi * 2.0
        ) % (math.pi * 2.0)
    return angles


def radar_scale_max(observations: list[AsteroidObservation]) -> float:
    """Return the adaptive log-scale maximum used by the Mission Control radar."""
    max_ld = max((obs.miss_distance_ld for obs in observations), default=0.0)
    return max(200.0, max_ld)


def ld_to_radius(ld: float, d_max: float, r_max: float) -> float:
    """Map miss distance in lunar distances onto the logarithmic radial scale."""
    safe = max(0.0, float(ld) if ld == ld else 0.0)
    denom = math.log10(d_max + 1.0)
    if denom <= 0.0:
        return 0.0
    return r_max * (math.log10(safe + 1.0) / denom)


def _ld_to_radius(ld: float) -> float:
    """Compatibility wrapper using the default 200 LD / README radar radius."""
    return ld_to_radius(ld, 200.0, _R_MAX)


def classify_object_threat(obs: AsteroidObservation) -> str:
    """Classify one object with the dashboard threat rules."""
    if obs.miss_distance_ld < 1.0:
        return "critical"
    if obs.miss_distance_ld < 10.0 or obs.is_potentially_hazardous:
        return "elevated"
    return "nominal"


def marker_color(obs: AsteroidObservation) -> str:
    """Return the dual-encoded marker color used by the live radar."""
    if obs.miss_distance_ld < 1.0:
        return _CRITICAL
    if obs.is_potentially_hazardous:
        return _PHA
    if classify_object_threat(obs) == "elevated":
        return _ELEVATED
    if obs.is_sentry_object:
        return _SENTRY
    return _NOMINAL


def _callout_title_color(obs: AsteroidObservation) -> str:
    if obs.miss_distance_ld < 1.0:
        return _CRITICAL_TEXT
    if obs.is_potentially_hazardous:
        return _PHA_TEXT
    if classify_object_threat(obs) == "elevated":
        return _ELEVATED_TEXT
    return _NOMINAL_TEXT


def _callout_border(obs: AsteroidObservation) -> str:
    if obs.miss_distance_ld < 1.0:
        return "#C45B5B"
    if obs.is_potentially_hazardous:
        return "#A86A3A"
    if classify_object_threat(obs) == "elevated":
        return "#A8883A"
    if obs.is_sentry_object:
        return "#8A6BB0"
    return "#2F8F72"


def _status_tokens(level: str) -> tuple[str, str, str, str]:
    if level == "CRITICAL":
        return (_CRITICAL_FILL, _CRITICAL, _CRITICAL_TEXT, "▲")
    if level == "ELEVATED":
        return (_ELEVATED_FILL, _ELEVATED, _ELEVATED_TEXT, "◆")
    return (_NOMINAL_FILL, _NOMINAL, _NOMINAL_TEXT, "●")


def _text_width(text: str, size: float, weight: int = 500) -> float:
    """Conservative monospace width so GitHub fallback fonts do not clip."""
    factor = 0.64 if weight >= 700 else 0.62
    return len(text) * size * factor


def _boxes_overlap(a: _Box, b: _Box, pad: float = 4.0) -> bool:
    return not (
        a.x + a.w + pad < b.x
        or b.x + b.w + pad < a.x
        or a.y + a.h + pad < b.y
        or b.y + b.h + pad < a.y
    )


def _clamp_box(box: _Box, margin: float = 8.0) -> _Box:
    min_y = _HEADER_H + 6.0
    max_y = _FOOTER_TOP - 6.0
    return _Box(
        x=max(margin, min(_WIDTH - box.w - margin, box.x)),
        y=max(min_y, min(max_y - box.h, box.y)),
        w=box.w,
        h=box.h,
    )


def _polar(cx: float, cy: float, radius: float, bearing_deg: float) -> tuple[float, float]:
    rad = (bearing_deg * math.pi) / 180.0
    return (cx + radius * math.sin(rad), cy - radius * math.cos(rad))


def _ring_set(d_max: float) -> list[float]:
    rings = [value for value in _DESKTOP_RINGS if value <= d_max + 0.01]
    if d_max > 0.0 and all(abs(value - d_max) > 0.01 for value in rings):
        rings.append(d_max)
    return rings


def _ring_label(ld: float, moon: bool) -> str:
    if moon:
        return "1 LD"
    if ld >= 100.0:
        return f"{int(round(ld))} LD"
    if abs(ld - round(ld)) < 0.001:
        return f"{int(round(ld))} LD"
    return f"{ld:g} LD"


def _short_name(name: str, max_len: int = 28) -> str:
    cleaned = name.strip()
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 1] + "…"


def _callout_copy(obs: AsteroidObservation) -> tuple[str, str]:
    title = _short_name(obs.name)
    dist = f"{obs.miss_distance_ld:.2f} LD"
    vel = f"{obs.relative_velocity_km_s:.2f} km/s"
    if obs.is_potentially_hazardous and obs.is_sentry_object:
        sub = f"{dist} · {vel} · PHA · Sentry"
    elif obs.is_potentially_hazardous:
        sub = f"{dist} · {vel} · PHA"
    elif obs.is_sentry_object:
        sub = f"{dist} · {vel} · Sentry"
    elif obs.miss_distance_ld < 1.0:
        sub = f"{dist} · {vel} · < 1 LD"
    else:
        sub = f"{dist} · {vel}"
    return title, sub


def _callout_size(title: str, sub: str) -> tuple[float, float]:
    width = max(
        124.0,
        max(_text_width(title, _TITLE_SIZE, 700), _text_width(sub, _SUB_SIZE, 400))
        + 2.0 * _CALLOUT_PAD_X
        + 12.0,
    )
    return width, _CALLOUT_H


def _callout_priority(obs: AsteroidObservation) -> int:
    if obs.miss_distance_ld < 1.0:
        return 0
    if obs.is_potentially_hazardous:
        return 1
    if classify_object_threat(obs) == "elevated":
        return 2
    if obs.is_sentry_object:
        return 3
    return 4


def _place_callouts(
    items: list[dict[str, float | AsteroidObservation | str]],
    reserved: list[_Box],
) -> list[dict[str, float | AsteroidObservation | str | _Box]]:
    placed = list(reserved)
    results: list[dict[str, float | AsteroidObservation | str | _Box]] = []
    dirs = (
        (1.0, 0.0),
        (1.0, -0.55),
        (1.0, 0.55),
        (-1.0, 0.0),
        (-1.0, -0.55),
        (-1.0, 0.55),
        (0.15, -1.0),
        (-0.15, -1.0),
        (0.15, 1.0),
        (-0.15, 1.0),
        (0.75, -0.9),
        (-0.75, -0.9),
        (0.75, 0.9),
        (-0.75, 0.9),
        (0.0, -1.0),
        (0.0, 1.0),
    )
    for item in items:
        width = float(item["w"])
        height = float(item["h"])
        x = float(item["x"])
        y = float(item["y"])
        outward_x = x - _CX
        outward_y = y - _CY
        ranked_dirs = sorted(
            dirs,
            key=lambda pair: pair[0] * outward_x + pair[1] * outward_y,
            reverse=True,
        )
        chosen: _Box | None = None
        for dist in (36.0, 52.0, 70.0, 90.0, 112.0, 136.0, 160.0, 184.0):
            for dx, dy in ranked_dirs:
                length = math.hypot(dx, dy) or 1.0
                lx = x + (dx / length) * dist
                ly = y + (dy / length) * dist
                raw = _Box(
                    x=lx - (width if dx < 0 else 0.0 if dx > 0 else width / 2.0),
                    y=ly - height / 2.0,
                    w=width,
                    h=height,
                )
                box = _clamp_box(raw)
                if any(_boxes_overlap(box, other, 6.0) for other in placed):
                    continue
                chosen = box
                break
            if chosen is not None:
                break
        if chosen is None:
            fallback = _clamp_box(_Box(x=x + 18.0, y=y - height - 12.0, w=width, h=height))
            chosen = fallback
            found = False
            y_cursor = _HEADER_H + 8.0
            while y_cursor <= _FOOTER_TOP - height - 8.0:
                for cand_x in (
                    8.0,
                    _WIDTH - width - 8.0,
                    max(8.0, x - width - 16.0),
                    min(_WIDTH - width - 8.0, x + 16.0),
                ):
                    box = _Box(x=cand_x, y=y_cursor, w=width, h=height)
                    if not any(_boxes_overlap(box, other, 5.0) for other in placed):
                        chosen = box
                        found = True
                        break
                if found:
                    break
                y_cursor += 8.0
        placed.append(chosen)
        packed = dict(item)
        packed["box"] = chosen
        results.append(packed)
    return results


def _hexagon_points(x: float, y: float, size: float) -> str:
    pts: list[str] = []
    for i in range(6):
        angle = (math.pi / 3.0) * i - math.pi / 6.0
        pts.append(f"{x + size * math.cos(angle):.1f},{y + size * math.sin(angle):.1f}")
    return " ".join(pts)


def _marker_markup(obs: AsteroidObservation, x: float, y: float, selected: bool) -> str:
    fill = marker_color(obs)
    stroke = _TEXT_PRIMARY if selected else _BG_VOID
    stroke_w = 1.8 if selected else 1.2
    if obs.miss_distance_ld < 1.0:
        size = 8.0 if selected else 6.5
        points = (
            f"{x:.1f},{y - size:.1f} "
            f"{x - size * 0.92:.1f},{y + size * 0.72:.1f} "
            f"{x + size * 0.92:.1f},{y + size * 0.72:.1f}"
        )
        return (
            f'<polygon points="{points}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{stroke_w}"/>'
        )
    if obs.is_potentially_hazardous:
        size = 7.2 if selected else 6.0
        return (
            f'<polygon points="{_hexagon_points(x, y, size)}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{stroke_w}"/>'
        )
    radius = 6.2 if selected else 4.4
    return (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="{stroke_w}"/>'
    )


def _legend_marker(kind: str, x: float, y: float) -> str:
    if kind == "pha":
        return (
            f'<polygon points="{_hexagon_points(x, y, 5.0)}" fill="{_PHA}" '
            f'stroke="{_BG_VOID}" stroke-width="1"/>'
        )
    if kind == "critical":
        size = 5.4
        points = (
            f"{x:.1f},{y - size:.1f} "
            f"{x - size * 0.92:.1f},{y + size * 0.72:.1f} "
            f"{x + size * 0.92:.1f},{y + size * 0.72:.1f}"
        )
        return f'<polygon points="{points}" fill="{_CRITICAL}"/>'
    if kind == "sentry":
        return (
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.2" fill="{_SENTRY}"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.5" fill="{_BG_VOID}"/>'
        )
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.2" fill="{_NOMINAL}"/>'


def render_radar_svg(snapshot: DailySnapshot) -> str:
    """Render a GitHub-safe Mission Control SVG radar for a DailySnapshot."""
    summary = snapshot.summary
    objects = list(snapshot.objects)
    d_max = radar_scale_max(objects)
    angles = assign_radar_angles(objects)
    selected_id = objects[0].neo_reference_id if objects else None
    badge_fill, badge_stroke, badge_text, badge_symbol = _status_tokens(summary.threat_level)

    closest_ld = (
        f"{summary.closest_approach_ld:.2f} LD"
        if summary.closest_approach_ld is not None
        else "—"
    )
    peak_vel = (
        f"{summary.fastest_velocity_km_s:.2f} km/s"
        if summary.fastest_velocity_km_s is not None
        else "—"
    )
    largest = (
        f"{summary.largest_diameter_max_m:,.1f} m"
        if summary.largest_diameter_max_m is not None
        else "—"
    )
    scale_label = f"LOG₁₀ · 0–{int(round(d_max))} LD"

    lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_WIDTH} {_HEIGHT}" '
        f'width="{_WIDTH}" height="{_HEIGHT}" role="img" '
        f'aria-label="NEO Sentinel Orbital Radar for {escape(snapshot.date_utc)}">',
        "  <!-- Self-contained dark Mission Control card -->",
        f'  <rect width="{_WIDTH}" height="{_HEIGHT}" rx="12" fill="{_BG_CANVAS}" '
        f'stroke="{_BORDER_DEFAULT}" stroke-width="1"/>',
        f'  <rect x="1" y="1" width="{_WIDTH - 2}" height="{_HEADER_H - 1:.0f}" '
        f'fill="{_BG_SURFACE_1}"/>',
        f'  <line x1="0" y1="{_HEADER_H:.0f}" x2="{_WIDTH}" y2="{_HEADER_H:.0f}" '
        f'stroke="{_BORDER_DEFAULT}" stroke-width="1"/>',
        f'  <rect x="1" y="{_FOOTER_TOP:.0f}" width="{_WIDTH - 2}" '
        f'height="{_HEIGHT - _FOOTER_TOP - 1:.0f}" fill="{_BG_SURFACE_1}"/>',
        f'  <line x1="0" y1="{_FOOTER_TOP:.0f}" x2="{_WIDTH}" y2="{_FOOTER_TOP:.0f}" '
        f'stroke="{_BORDER_DEFAULT}" stroke-width="1"/>',
        f'  <rect x="12" y="{_HEADER_H + 8:.0f}" width="{_WIDTH - 24}" '
        f'height="{_FOOTER_TOP - _HEADER_H - 16:.0f}" rx="8" fill="{_BG_VOID}"/>',
        "",
        "  <!-- Header: identity, scale, scan date, object count, legend, status -->",
        f'  <text x="20" y="26" fill="{_TEXT_PRIMARY}" font-family="{_FONT_UI}" '
        f'font-size="13" font-weight="700" letter-spacing="1.1">ORBITAL RADAR</text>',
        f'  <rect x="148" y="12" width="132" height="20" rx="10" fill="{_BG_SURFACE_2}" '
        f'stroke="{_BORDER_DEFAULT}"/>',
        f'  <text x="214" y="26" fill="{_ACCENT}" font-family="{_FONT_MONO}" '
        f'font-size="10" font-weight="500" text-anchor="middle">{escape(scale_label)}</text>',
        f'  <text x="20" y="48" fill="{_TEXT_SECONDARY}" font-family="{_FONT_MONO}" '
        f'font-size="11">{escape(snapshot.date_utc)} UTC  ·  {summary.total_count} objects  ·  '
        f'{summary.pha_count} PHA  ·  Closest {escape(closest_ld)}  ·  '
        f'Peak {escape(peak_vel)}  ·  Largest {escape(largest)}</text>',
        "  <g id=\"radar-legend\">",
        f"    {_legend_marker('neo', 430, 24)}",
        f'    <text x="440" y="28" fill="{_TEXT_SECONDARY}" font-family="{_FONT_MONO}" '
        f'font-size="10">NEO</text>',
        f"    {_legend_marker('pha', 486, 24)}",
        f'    <text x="496" y="28" fill="{_TEXT_SECONDARY}" font-family="{_FONT_MONO}" '
        f'font-size="10">PHA</text>',
        f"    {_legend_marker('critical', 542, 24)}",
        f'    <text x="554" y="28" fill="{_TEXT_SECONDARY}" font-family="{_FONT_MONO}" '
        f'font-size="10">&lt; 1 LD</text>',
        f"    {_legend_marker('sentry', 616, 24)}",
        f'    <text x="626" y="28" fill="{_TEXT_SECONDARY}" font-family="{_FONT_MONO}" '
        f'font-size="10">SENTRY</text>',
        "  </g>",
        f'  <rect x="812" y="16" width="128" height="28" rx="14" fill="{badge_fill}" '
        f'stroke="{badge_stroke}" stroke-width="1.2"/>',
        f'  <text x="876" y="34" fill="{badge_text}" font-family="{_FONT_MONO}" '
        f'font-size="11" font-weight="700" text-anchor="middle">'
        f"{badge_symbol} {escape(summary.threat_level)}</text>",
        "",
        '  <g id="radar-grid">',
    ]

    reserved: list[_Box] = [
        _Box(0.0, 0.0, float(_WIDTH), _HEADER_H),
        _Box(0.0, _FOOTER_TOP, float(_WIDTH), _HEIGHT - _FOOTER_TOP),
        _Box(_CX - 34.0, _CY - 24.0, 68.0, 54.0),
    ]

    cross = _R_MAX * 2.08
    diag = cross * 0.67
    lines.extend(
        [
            f'    <line x1="{_CX - cross / 2:.1f}" y1="{_CY:.1f}" '
            f'x2="{_CX + cross / 2:.1f}" y2="{_CY:.1f}" stroke="{_CROSSHAIR}"/>',
            f'    <line x1="{_CX:.1f}" y1="{_CY - cross / 2:.1f}" '
            f'x2="{_CX:.1f}" y2="{_CY + cross / 2:.1f}" stroke="{_CROSSHAIR}"/>',
            f'    <line x1="{_CX - diag / 2:.1f}" y1="{_CY - diag / 2:.1f}" '
            f'x2="{_CX + diag / 2:.1f}" y2="{_CY + diag / 2:.1f}" stroke="{_DIAGONAL}"/>',
            f'    <line x1="{_CX - diag / 2:.1f}" y1="{_CY + diag / 2:.1f}" '
            f'x2="{_CX + diag / 2:.1f}" y2="{_CY - diag / 2:.1f}" stroke="{_DIAGONAL}"/>',
        ]
    )

    ring_label_boxes: list[_Box] = []
    for ring_ld in _ring_set(d_max):
        radius = ld_to_radius(ring_ld, d_max, _R_MAX)
        moon = abs(ring_ld - 1.0) < 0.001
        outer = abs(ring_ld - d_max) < 0.001
        stroke = _ACCENT if moon else (_RING_OUTER if outer else _RING)
        dash = ' stroke-dasharray="4 3"' if moon else ""
        stroke_w = "1.25" if moon else "1"
        opacity = ' stroke-opacity="0.65"' if moon else ""
        label = _ring_label(ring_ld, moon)
        tw = _text_width(label, 9.5, 500 if moon else 400) + 10.0
        th = 13.0
        bearing = 42.0
        radial = radius + 10.0
        lx = 0.0
        ly = 0.0
        box = _Box(0.0, 0.0, tw, th + 2.0)
        for attempt in range(10):
            label_x, label_y = _polar(_CX, _CY, radial, bearing)
            lx = label_x + 3.0
            ly = label_y + 3.0
            box = _Box(lx - 3.0, ly - 11.0, tw, th + 2.0)
            hits = any(_boxes_overlap(box, other, 3.0) for other in ring_label_boxes) or any(
                _boxes_overlap(box, other, 2.0) for other in reserved
            )
            in_bounds = (
                box.x > 16.0
                and box.y > _HEADER_H + 8.0
                and box.x + box.w < _WIDTH - 16.0
                and box.y + box.h < _FOOTER_TOP - 8.0
            )
            if not hits and in_bounds:
                break
            radial += 8.0
            bearing += 7.0 if attempt % 2 == 0 else -5.0
        ring_label_boxes.append(box)
        reserved.append(box)
        label_color = _ACCENT if moon else _TEXT_MUTED
        weight = 500 if moon else 400
        lines.extend(
            [
                f'    <circle cx="{_CX:.1f}" cy="{_CY:.1f}" r="{radius:.1f}" fill="none" '
                f'stroke="{stroke}"{opacity} stroke-width="{stroke_w}"{dash}/>',
                f'    <rect x="{lx - 3.0:.1f}" y="{ly - 10.0:.1f}" width="{tw:.1f}" '
                f'height="{th:.1f}" rx="3" fill="{_RING_LABEL_BG}"/>',
                f'    <text x="{lx:.1f}" y="{ly:.1f}" fill="{label_color}" '
                f'font-family="{_FONT_MONO}" font-size="9.5" font-weight="{weight}">'
                f"{escape(label)}</text>",
            ]
        )

    for deg in (0, 90, 180, 270):
        px, py = _polar(_CX, _CY, _R_MAX + 16.0, float(deg))
        anchor = "start" if deg == 90 else "end" if deg == 270 else "middle"
        dx = 2.0 if deg == 90 else -2.0 if deg == 270 else 0.0
        dy = -2.0 if deg == 0 else 10.0 if deg == 180 else 3.0
        tw = 26.0
        box_x = px + dx if anchor == "start" else px + dx - tw if anchor == "end" else px - tw / 2.0
        reserved.append(_Box(box_x - 2.0, py + dy - 12.0, tw + 4.0, 16.0))
        lines.append(
            f'    <text x="{px + dx:.1f}" y="{py + dy:.1f}" text-anchor="{anchor}" '
            f'fill="{_TEXT_MUTED}" fill-opacity="0.78" font-family="{_FONT_MONO}" '
            f'font-size="9">{deg}°</text>'
        )

    moon_r = ld_to_radius(1.0, d_max, _R_MAX)
    moon_x = _CX
    moon_y = _CY - moon_r
    reserved.extend(
        [
            _Box(moon_x - 10.0, moon_y - 10.0, 20.0, 20.0),
            _Box(moon_x + 5.0, moon_y - 16.0, 40.0, 14.0),
        ]
    )
    lines.extend(
        [
            "    <!-- Earth and 1 LD Moon marker -->",
            f'    <circle cx="{_CX:.1f}" cy="{_CY:.1f}" r="9" fill="{_ACCENT}" fill-opacity="0.14"/>',
            f'    <circle cx="{_CX:.1f}" cy="{_CY:.1f}" r="5.5" fill="{_EARTH_BODY}" '
            f'stroke="{_EARTH_STROKE}" stroke-width="1.2"/>',
            f'    <text x="{_CX:.1f}" y="{_CY + 18:.1f}" text-anchor="middle" fill="{_EARTH_LABEL}" '
            f'font-family="{_FONT_MONO}" font-size="9" font-weight="500" letter-spacing="0.6">EARTH</text>',
            f'    <circle cx="{moon_x:.1f}" cy="{moon_y:.1f}" r="3.2" fill="{_MOON_FILL}"/>',
            f'    <text x="{moon_x + 7.0:.1f}" y="{moon_y - 6.0:.1f}" fill="{_TEXT_SECONDARY}" '
            f'font-family="{_FONT_MONO}" font-size="8.5">MOON</text>',
            "  </g>",
            "",
            '  <g id="neo-objects">',
        ]
    )

    plotted: list[_Plotted] = []
    for obs in objects:
        radius = ld_to_radius(obs.miss_distance_ld, d_max, _R_MAX)
        angle = angles[obs.neo_reference_id]
        x = _CX + radius * math.cos(angle)
        y = _CY + radius * math.sin(angle)
        plotted.append(
            _Plotted(
                obs=obs,
                angle=angle,
                radius=radius,
                x=x,
                y=y,
                threat=classify_object_threat(obs),
                color=marker_color(obs),
            )
        )
        reserved.append(_Box(x - 10.0, y - 10.0, 20.0, 20.0))

    callout_items: list[dict[str, float | AsteroidObservation | str]] = []
    for item in sorted(plotted, key=lambda row: _callout_priority(row.obs)):
        title, sub = _callout_copy(item.obs)
        width, height = _callout_size(title, sub)
        callout_items.append(
            {
                "obs": item.obs,
                "x": item.x,
                "y": item.y,
                "w": width,
                "h": height,
                "title": title,
                "sub": sub,
            }
        )
    callouts = _place_callouts(callout_items, reserved)

    lines.append('    <g id="radar-leaders">')
    for callout in callouts:
        obs = callout["obs"]
        assert isinstance(obs, AsteroidObservation)
        box = callout["box"]
        assert isinstance(box, _Box)
        x = float(callout["x"])
        y = float(callout["y"])
        tx = box.x + (box.w if box.x + box.w / 2.0 < x else 0.0)
        ty = box.y + box.h / 2.0
        lines.append(
            f'      <line x1="{x:.1f}" y1="{y:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" '
            f'stroke="{marker_color(obs)}" stroke-opacity="0.6"/>'
        )
    lines.append("    </g>")

    for item in plotted:
        obs = item.obs
        selected = obs.neo_reference_id == selected_id
        tooltip = (
            f"{obs.name} | {obs.miss_distance_ld:.2f} LD "
            f"({obs.miss_distance_km:,.0f} km) | "
            f"{obs.estimated_diameter_min_m:.1f}-{obs.estimated_diameter_max_m:.1f} m | "
            f"{obs.relative_velocity_km_s:.2f} km/s "
            f"(Mach {obs.relative_velocity_mach:.0f})"
        )
        flags: list[str] = []
        if obs.is_potentially_hazardous:
            flags.append("PHA")
        if obs.is_sentry_object:
            flags.append("Sentry")
        if flags:
            tooltip = f"{tooltip} | {' · '.join(flags)}"
        lines.append("    <g>")
        lines.append(f"      <title>{escape(tooltip)}</title>")
        if selected:
            lines.append(
                f'      <circle cx="{item.x:.1f}" cy="{item.y:.1f}" r="16" '
                f'fill="{item.color}" fill-opacity="0.14" stroke="{item.color}" '
                f'stroke-opacity="0.45"/>'
            )
            lines.append(
                f'      <circle cx="{item.x:.1f}" cy="{item.y:.1f}" r="25" fill="none" '
                f'stroke="{item.color}" stroke-opacity="0.22" stroke-dasharray="2 3"/>'
            )
        lines.append(f"      {_marker_markup(obs, item.x, item.y, selected)}")
        lines.append("    </g>")
    lines.append("  </g>")
    lines.append("")
    lines.append('  <g id="radar-callouts">')
    for callout in callouts:
        obs = callout["obs"]
        assert isinstance(obs, AsteroidObservation)
        box = callout["box"]
        assert isinstance(box, _Box)
        title = str(callout["title"])
        sub = str(callout["sub"])
        selected = obs.neo_reference_id == selected_id
        bg = "#2E1E24" if obs.miss_distance_ld < 1.0 and selected else _CALLOUT_BG
        border = _ACCENT if selected else _callout_border(obs)
        lines.extend(
            [
                f'    <g id="callout-{escape(obs.neo_reference_id)}">',
                f'      <rect x="{box.x:.1f}" y="{box.y:.1f}" width="{box.w:.1f}" '
                f'height="{box.h:.1f}" rx="6" fill="{bg}" stroke="{border}"/>',
                f'      <circle cx="{box.x + 12.0:.1f}" cy="{box.y + 13.0:.1f}" r="3.2" '
                f'fill="{marker_color(obs)}"/>',
                f'      <text x="{box.x + 20.0:.1f}" y="{box.y + 16.0:.1f}" '
                f'fill="{_callout_title_color(obs)}" font-family="{_FONT_MONO}" '
                f'font-size="11" font-weight="700">{escape(title)}</text>',
                f'      <text x="{box.x + 10.0:.1f}" y="{box.y + 29.0:.1f}" '
                f'fill="{_TEXT_SECONDARY}" font-family="{_FONT_MONO}" '
                f'font-size="10">{escape(sub)}</text>',
                "    </g>",
            ]
        )
    lines.append("  </g>")

    if not objects:
        lines.append(
            f'  <text x="{_CX:.1f}" y="{_CY + 48:.1f}" text-anchor="middle" '
            f'fill="{_TEXT_MUTED}" font-family="{_FONT_MONO}" font-size="11">'
            f"No close approaches reported</text>"
        )

    if objects:
        min_ld = min(obs.miss_distance_ld for obs in objects)
        max_ld = max(obs.miss_distance_ld for obs in objects)
        footer_left = (
            f"{snapshot.date_utc}  ·  {len(objects)} plotted  ·  "
            f"{min_ld:.2f}–{max_ld:.2f} LD"
        )
    else:
        footer_left = f"{snapshot.date_utc}  ·  0 plotted"

    locked = ""
    if objects:
        closest = min(objects, key=lambda obs: (obs.miss_distance_ld, obs.neo_reference_id))
        locked = f"CLOSEST: {closest.name}  ·  {closest.miss_distance_ld:.4f} LD"

    lines.extend(
        [
            "",
            "  <!-- Footer: scan summary and NASA attribution -->",
            f'  <text x="20" y="722" fill="{_TEXT_SECONDARY}" font-family="{_FONT_MONO}" '
            f'font-size="11">{escape(footer_left)}</text>',
            f'  <text x="480" y="722" fill="{_ACCENT}" font-family="{_FONT_MONO}" '
            f'font-size="11" text-anchor="middle">{escape(locked)}</text>',
            f'  <text x="940" y="722" fill="{_TEXT_MUTED}" font-family="{_FONT_MONO}" '
            f'font-size="10" text-anchor="end">Source: NASA NeoWs / JPL CNEOS</text>',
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
