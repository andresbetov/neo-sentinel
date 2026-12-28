/** Adaptive logarithmic orbital radar with callouts, zoom, and hit targets. */

import { escapeHtml, fmt, hashAngle, threatSymbol } from "./data.js";

const GOLDEN_ANGLE = Math.PI * (3 - Math.sqrt(5));
const DESKTOP_RINGS = [1, 5, 20, 50, 100, 200];
const MOBILE_RINGS = [1, 5, 20, 200];

export function radarScaleMax(objects) {
  const maxLd = objects.reduce((m, o) => Math.max(m, o.missLd), 0);
  return Math.max(200, maxLd);
}

export function ldToRadius(ld, dMax, rMax) {
  const safe = Math.max(0, Number(ld) || 0);
  return rMax * (Math.log10(safe + 1) / Math.log10(dMax + 1));
}

export function assignRadarAngles(objects) {
  const ranked = [...objects].sort((a, b) => a.missLd - b.missLd || String(a.id).localeCompare(String(b.id)));
  const n = ranked.length;
  if (!n) return objects;
  let seed = 0;
  for (const obj of ranked) {
    seed = (seed + hashAngle(obj.id || obj.name)) % (Math.PI * 2);
  }
  ranked.forEach((obj, i) => {
    const jitter = ((hashAngle(obj.id || obj.name) / (Math.PI * 2)) - 0.5) * 0.18;
    obj.angle = (seed + i * GOLDEN_ANGLE + jitter + Math.PI * 2) % (Math.PI * 2);
  });
  return objects;
}

function ringSet(dMax, mobile) {
  const base = (mobile ? MOBILE_RINGS : DESKTOP_RINGS).filter((v) => v <= dMax + 0.01);
  if (!base.includes(dMax) && dMax > 0) base.push(dMax);
  return base;
}

function markerColor(obj) {
  if (obj.missLd < 1) return "#F87171";
  if (obj.pha) return "#FB923C";
  if (obj.threat === "elevated") return "#FBBF24";
  if (obj.sentry) return "#C084FC";
  return "#34D399";
}

function markerShape(obj, x, y, selected) {
  const fill = markerColor(obj);
  const r = selected ? 6.2 : obj.pha || obj.missLd < 1 ? 5.4 : 4.4;
  if (obj.missLd < 1) {
    const s = selected ? 8 : 6.5;
    return `<polygon points="${x},${y - s} ${x - s * 0.92},${y + s * 0.72} ${x + s * 0.92},${y + s * 0.72}" fill="${fill}" stroke="${selected ? "#EEF2F7" : "#05070B"}" stroke-width="${selected ? 1.8 : 1.2}" />`;
  }
  if (obj.pha) {
    const s = selected ? 7.2 : 6;
    const pts = [];
    for (let i = 0; i < 6; i += 1) {
      const a = (Math.PI / 3) * i - Math.PI / 6;
      pts.push(`${(x + s * Math.cos(a)).toFixed(1)},${(y + s * Math.sin(a)).toFixed(1)}`);
    }
    return `<polygon points="${pts.join(" ")}" fill="${fill}" stroke="${selected ? "#EEF2F7" : "#05070B"}" stroke-width="${selected ? 1.8 : 1.2}" />`;
  }
  return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r}" fill="${fill}" stroke="${selected ? "#EEF2F7" : "#05070B"}" stroke-width="${selected ? 1.8 : 1.2}" />`;
}

function boxesOverlap(a, b, pad = 4) {
  return !(a.x + a.w + pad < b.x || b.x + b.w + pad < a.x || a.y + a.h + pad < b.y || b.y + b.h + pad < a.y);
}

function clampBox(box, width, height, margin = 6) {
  return {
    ...box,
    x: Math.max(margin, Math.min(width - box.w - margin, box.x)),
    y: Math.max(margin, Math.min(height - box.h - margin, box.y)),
  };
}

let measureCtx = null;
function textWidth(text, size, weight = 500) {
  if (typeof document !== "undefined") {
    if (!measureCtx) {
      const canvas = document.createElement("canvas");
      measureCtx = canvas.getContext("2d");
    }
    if (measureCtx) {
      measureCtx.font = `${weight} ${size}px "JetBrains Mono", ui-monospace, monospace`;
      return measureCtx.measureText(String(text)).width;
    }
  }
  return String(text).length * size * 0.62;
}

function polar(cx, cy, r, bearingDeg) {
  const rad = (bearingDeg * Math.PI) / 180;
  return {
    x: cx + r * Math.sin(rad),
    y: cy - r * Math.cos(rad),
  };
}

function placeCallouts(items, width, height, reserved) {
  const placed = [...reserved];
  const results = [];
  const dirs = [
    [1, 0], [1, -0.55], [1, 0.55], [-1, 0], [-1, -0.55], [-1, 0.55],
    [0.15, -1], [-0.15, -1], [0.15, 1], [-0.15, 1],
    [0.75, -0.9], [-0.75, -0.9], [0.75, 0.9], [-0.75, 0.9],
    [0, -1], [0, 1],
  ];
  for (const item of items) {
    const w = item.w;
    const h = item.h;
    const outwardX = item.x - (item.cx || item.x);
    const outwardY = item.y - (item.cy || item.y);
    const rankedDirs = [...dirs].sort((a, b) => {
      const da = a[0] * outwardX + a[1] * outwardY;
      const db = b[0] * outwardX + b[1] * outwardY;
      return db - da;
    });
    let chosen = null;
    for (const dist of [36, 52, 70, 90, 112, 136, 160]) {
      for (const [dx, dy] of rankedDirs) {
        const len = Math.hypot(dx, dy) || 1;
        const lx = item.x + (dx / len) * dist;
        const ly = item.y + (dy / len) * dist;
        const raw = {
          x: lx - (dx < 0 ? w : dx > 0 ? 0 : w / 2),
          y: ly - h / 2,
          w,
          h,
        };
        const box = clampBox(raw, width, height, 8);
        if (placed.some((p) => boxesOverlap(box, p, 6))) continue;
        chosen = box;
        break;
      }
      if (chosen) break;
    }
    if (!chosen) {
      const fallback = clampBox({
        x: item.x + 18,
        y: item.y - h - 12,
        w,
        h,
      }, width, height, 8);
      chosen = fallback;
      for (let y = 8; y <= height - h - 8; y += 8) {
        for (const x of [8, width - w - 8, Math.max(8, item.x - w - 16), Math.min(width - w - 8, item.x + 16)]) {
          const box = { x, y, w, h };
          if (!placed.some((p) => boxesOverlap(box, p, 5))) {
            chosen = box;
            y = height;
            break;
          }
        }
      }
    }
    placed.push(chosen);
    results.push({ ...item, box: chosen });
  }
  return results;
}

function calloutPriority(obj, selectedKey) {
  if (obj.key === selectedKey) return 0;
  if (obj.missLd < 1) return 1;
  if (obj.pha) return 2;
  if (obj.threat === "elevated") return 3;
  return 4;
}

function ringLabel(ld, moon) {
  if (moon) return "1 LD";
  return `${ld >= 100 ? Math.round(ld) : ld} LD`;
}

export function renderRadar(container, options) {
  const {
    objects,
    selectedKey,
    hoverKey,
    filterFn,
    zoom,
    mobile,
    unit,
  } = options;

  assignRadarAngles(objects);

  const width = Math.max(320, container.clientWidth || (mobile ? 354 : 820));
  const height = Math.max(280, container.clientHeight || (mobile ? 316 : 546));
  const cx = width / 2;
  const cy = height / 2 + (mobile ? 2 : 0);
  const pad = mobile ? 30 : 38;
  const rMax = Math.max(48, Math.min(width, height) / 2 - pad) * Math.min(zoom, 1.15);
  const dMax = radarScaleMax(objects);
  const rings = ringSet(dMax, mobile);

  const moonR = ldToRadius(1, dMax, rMax);
  const moonX = cx;
  const moonY = cy - moonR;
  const moonLabel = { x: moonX + 7, y: moonY - 6 };
  const reserved = [
    { x: cx - 34, y: cy - 24, w: 68, h: 54 },
    { x: moonX - 10, y: moonY - 10, w: 20, h: 20 },
    { x: moonLabel.x - 2, y: moonLabel.y - 10, w: 40, h: 14 },
  ];
  const ringLabelBoxes = [];
  const degreeMarks = [0, 90, 180, 270].map((deg) => {
    const pt = polar(cx, cy, rMax + (mobile ? 14 : 16), deg);
    const anchor = deg === 90 ? "start" : deg === 270 ? "end" : "middle";
    const dx = deg === 90 ? 2 : deg === 270 ? -2 : 0;
    const dy = deg === 0 ? -2 : deg === 180 ? 10 : 3;
    const label = `${deg}°`;
    const tw = 26;
    const boxX = anchor === "start" ? pt.x + dx : anchor === "end" ? pt.x + dx - tw : pt.x - tw / 2;
    reserved.push({ x: boxX - 2, y: pt.y + dy - 12, w: tw + 4, h: 16 });
    return `<text x="${(pt.x + dx).toFixed(1)}" y="${(pt.y + dy).toFixed(1)}" text-anchor="${anchor}" fill="#738296" fill-opacity="0.78" font-family="JetBrains Mono, ui-monospace, monospace" font-size="${mobile ? 8.5 : 9}">${label}</text>`;
  }).join("");

  const ringMarkup = rings.map((ld) => {
    const r = ldToRadius(ld, dMax, rMax);
    const moon = Math.abs(ld - 1) < 0.001;
    const outer = Math.abs(ld - dMax) < 0.001;
    const stroke = moon ? "#38BDF8" : outer ? "rgba(238,242,247,0.15)" : "rgba(238,242,247,0.11)";
    const dash = moon ? 'stroke-dasharray="4 3"' : "";
    const sw = moon ? 1.25 : 1;
    const label = ringLabel(ld, moon);
    const tw = Math.ceil(textWidth(label, mobile ? 8.5 : 9.5, moon ? 500 : 400)) + 10;
    const th = 13;
    let bearing = 42;
    let radial = r + 10;
    let box = null;
    let lx = 0;
    let ly = 0;
    for (let attempt = 0; attempt < 10; attempt += 1) {
      const labelPt = polar(cx, cy, radial, bearing);
      lx = labelPt.x + 3;
      ly = labelPt.y + 3;
      box = { x: lx - 3, y: ly - 11, w: tw, h: th + 2 };
      const hits = ringLabelBoxes.some((p) => boxesOverlap(box, p, 3))
        || reserved.some((p) => boxesOverlap(box, p, 2));
      if (!hits && box.x > 4 && box.y > 4 && box.x + box.w < width - 4 && box.y + box.h < height - 4) break;
      radial += 8;
      bearing += attempt % 2 === 0 ? 7 : -5;
    }
    ringLabelBoxes.push(box);
    reserved.push(box);
    return `
      <circle cx="${cx}" cy="${cy}" r="${r.toFixed(1)}" fill="none" stroke="${stroke}" stroke-opacity="${moon ? 0.65 : 1}" stroke-width="${sw}" ${dash} />
      <g>
        <rect x="${(lx - 3).toFixed(1)}" y="${(ly - 10).toFixed(1)}" width="${tw}" height="${th}" rx="3" fill="#05070BEB" />
        <text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" fill="${moon ? "#38BDF8" : "#738296"}" font-family="JetBrains Mono, ui-monospace, monospace" font-size="${mobile ? 8.5 : 9.5}" font-weight="${moon ? 500 : 400}">${label}</text>
      </g>
    `;
  }).join("");

  const plotted = objects.map((obj) => {
    const r = ldToRadius(obj.missLd, dMax, rMax);
    const x = cx + r * Math.cos(obj.angle);
    const y = cy + r * Math.sin(obj.angle);
    reserved.push({ x: x - 10, y: y - 10, w: 20, h: 20 });
    return { obj, x, y, r };
  });

  const calloutItems = plotted
    .filter(({ obj }) => {
      if (mobile) return obj.key === selectedKey;
      return true;
    })
    .sort((a, b) => calloutPriority(a.obj, selectedKey) - calloutPriority(b.obj, selectedKey))
    .map(({ obj, x, y }) => {
      if (mobile) {
        const text = `${obj.name} · ${fmt(obj.missLd, 2)} LD`;
        const w = Math.ceil(textWidth(text, 10, 700)) + 18;
        return { obj, x, y, cx, cy, w: Math.max(w, 96), h: 22, text };
      }
      const title = `${threatSymbol(obj.threat)} ${obj.name}`;
      const dist = unit === "km" ? `${Math.round(obj.missKm).toLocaleString("en-US")} km` : `${fmt(obj.missLd, 2)} LD`;
      const sub = obj.pha ? `${dist} · PHA` : obj.threat === "elevated" ? `${dist} · Elevated` : `${dist} · ${fmt(obj.vKms, 1)} km/s`;
      const w = Math.ceil(Math.max(textWidth(title, 11, 700), textWidth(sub, 10, 400))) + 22;
      return { obj, x, y, cx, cy, w: Math.max(118, w), h: 34, title, sub };
    });

  const callouts = placeCallouts(calloutItems, width, height, reserved);

  const nodes = plotted.map(({ obj, x, y }) => {
    const selected = obj.key === selectedKey;
    const hovered = obj.key === hoverKey;
    const dimmed = filterFn && !filterFn(obj);
    const color = markerColor(obj);
    const halo = selected
      ? `
        <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="16" fill="${color}" fill-opacity="0.14" stroke="${color}" stroke-opacity="0.45" />
        <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="25" fill="none" stroke="${color}" stroke-opacity="0.22" stroke-dasharray="2 3" />
      `
      : hovered
        ? `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="12" fill="${color}" fill-opacity="0.16" />`
        : "";
    return `
      <g class="neo-node${dimmed ? " dimmed" : ""}" data-key="${escapeHtml(obj.key)}" tabindex="0" role="button"
         aria-label="${escapeHtml(obj.name)} at ${fmt(obj.missLd, 4)} lunar distances">
        ${halo}
        ${markerShape(obj, x, y, selected)}
      </g>
    `;
  }).join("");

  const leaders = callouts.map(({ obj, x, y, box }) => {
    const tx = box.x + (box.x + box.w / 2 < x ? box.w : 0);
    const ty = box.y + box.h / 2;
    const color = markerColor(obj);
    return `<line x1="${x.toFixed(1)}" y1="${y.toFixed(1)}" x2="${tx.toFixed(1)}" y2="${ty.toFixed(1)}" stroke="${color}" stroke-opacity="0.6" />`;
  }).join("");

  const calloutMarkup = callouts.map(({ obj, box, text, title, sub }) => {
    const selected = obj.key === selectedKey;
    const titleColor = obj.missLd < 1 ? "#FCA5A5" : obj.pha ? "#FDBA74" : obj.threat === "elevated" ? "#FDE68A" : "#6EE7B7";
    const border = obj.missLd < 1 ? "#F87171B8" : obj.pha ? "#FB923C61" : obj.threat === "elevated" ? "#FBBF2461" : "#34D39961";
    const bg = obj.missLd < 1 && selected ? "#2E1E24F5" : "#131922F5";
    if (mobile) {
      return `
        <g class="radar-callout" data-key="${escapeHtml(obj.key)}">
          <rect x="${box.x.toFixed(1)}" y="${box.y.toFixed(1)}" width="${box.w.toFixed(1)}" height="${box.h}" rx="11" fill="#131922" stroke="#38BDF8" />
          <text x="${(box.x + 9).toFixed(1)}" y="${(box.y + 15).toFixed(1)}" fill="#EEF2F7" font-family="JetBrains Mono, ui-monospace, monospace" font-size="10" font-weight="700">${escapeHtml(text)}</text>
        </g>
      `;
    }
    return `
      <g class="radar-callout" data-key="${escapeHtml(obj.key)}">
        <rect x="${box.x.toFixed(1)}" y="${box.y.toFixed(1)}" width="${box.w.toFixed(1)}" height="${box.h}" rx="6" fill="${bg}" stroke="${border}" />
        <text x="${(box.x + 10).toFixed(1)}" y="${(box.y + 14).toFixed(1)}" fill="${titleColor}" font-family="JetBrains Mono, ui-monospace, monospace" font-size="11" font-weight="700">${escapeHtml(title)}</text>
        <text x="${(box.x + 10).toFixed(1)}" y="${(box.y + 27).toFixed(1)}" fill="#9BA7B8" font-family="JetBrains Mono, ui-monospace, monospace" font-size="10">${escapeHtml(sub)}</text>
      </g>
    `;
  }).join("");

  const empty = objects.length === 0
    ? `<text x="${cx}" y="${cy + 48}" text-anchor="middle" fill="#738296" font-family="JetBrains Mono, ui-monospace, monospace" font-size="11">NO CLOSE APPROACHES REPORTED</text>`
    : "";

  const cross = rMax * 2.08;
  const diag = cross * 0.67;

  container.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Interactive logarithmic orbital proximity radar">
      <line x1="${cx - cross / 2}" y1="${cy}" x2="${cx + cross / 2}" y2="${cy}" stroke="rgba(238,242,247,0.06)" />
      <line x1="${cx}" y1="${cy - cross / 2}" x2="${cx}" y2="${cy + cross / 2}" stroke="rgba(238,242,247,0.06)" />
      <line x1="${cx - diag / 2}" y1="${cy - diag / 2}" x2="${cx + diag / 2}" y2="${cy + diag / 2}" stroke="rgba(238,242,247,0.04)" />
      <line x1="${cx - diag / 2}" y1="${cy + diag / 2}" x2="${cx + diag / 2}" y2="${cy - diag / 2}" stroke="rgba(238,242,247,0.04)" />
      ${ringMarkup}
      ${degreeMarks}
      <circle cx="${cx}" cy="${cy}" r="9" fill="#38BDF8" fill-opacity="0.14" />
      <circle cx="${cx}" cy="${cy}" r="5.5" fill="#0EA5E9" stroke="#BAE6FD" stroke-width="1.2" />
      <text x="${cx}" y="${cy + 18}" text-anchor="middle" fill="#7DD3FC" font-family="JetBrains Mono, ui-monospace, monospace" font-size="9" font-weight="500" letter-spacing="0.6">EARTH</text>
      <circle cx="${moonX.toFixed(1)}" cy="${moonY.toFixed(1)}" r="3.2" fill="#CBD5E1" />
      <text x="${moonLabel.x.toFixed(1)}" y="${moonLabel.y.toFixed(1)}" fill="#9BA7B8" font-family="JetBrains Mono, ui-monospace, monospace" font-size="8.5">MOON</text>
      ${leaders}
      ${nodes}
      ${calloutMarkup}
      ${empty}
    </svg>
  `;

  return { width, height, dMax, plotted };
}

export function markerPoint(container, key) {
  const node = container.querySelector(`.neo-node[data-key="${CSS.escape(key)}"]`);
  if (!node) return null;
  const well = container.parentElement;
  const nr = node.getBoundingClientRect();
  const wr = well.getBoundingClientRect();
  return { x: nr.left - wr.left + nr.width / 2, y: nr.top - wr.top + nr.height / 2 };
}
