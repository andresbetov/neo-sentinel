/** Adaptive logarithmic orbital radar with callouts, zoom, and hit targets. */

import { escapeHtml, fmt, threatSymbol } from "./data.js";

const RING_CANDIDATES = [1, 5, 15, 20, 50, 100, 200, 500, 1000];

export function radarScaleMax(objects) {
  const maxLd = objects.reduce((m, o) => Math.max(m, o.missLd), 0);
  return Math.max(200, maxLd);
}

export function ldToRadius(ld, dMax, rMax) {
  const safe = Math.max(0, Number(ld) || 0);
  return rMax * (Math.log10(safe + 1) / Math.log10(dMax + 1));
}

function ringSet(dMax, mobile) {
  if (mobile) {
    return [1, 5, 20, dMax].filter((v, i, arr) => v <= dMax + 0.01 && arr.indexOf(v) === i);
  }
  const rings = RING_CANDIDATES.filter((v) => v < dMax - 0.5);
  if (!rings.includes(1) && dMax >= 1) rings.unshift(1);
  rings.push(dMax);
  return rings;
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

function placeCallouts(items, width, height, reserved) {
  const placed = [...reserved];
  const results = [];
  const dirs = [
    [1, 0], [1, -0.55], [1, 0.55], [-1, 0], [-1, -0.55], [-1, 0.55],
    [0.2, -1], [-0.2, -1], [0.2, 1], [-0.2, 1], [0.75, -0.9], [-0.75, -0.9],
  ];
  for (const item of items) {
    const w = item.w;
    const h = item.h;
    let chosen = null;
    for (const dist of [28, 42, 58, 76, 96]) {
      for (const [dx, dy] of dirs) {
        const len = Math.hypot(dx, dy) || 1;
        const lx = item.x + (dx / len) * dist;
        const ly = item.y + (dy / len) * dist;
        const box = {
          x: Math.max(6, Math.min(width - w - 6, lx - (dx < 0 ? w : dx > 0 ? 0 : w / 2))),
          y: Math.max(6, Math.min(height - h - 6, ly - h / 2)),
          w,
          h,
        };
        if (placed.some((p) => boxesOverlap(box, p))) continue;
        chosen = box;
        break;
      }
      if (chosen) break;
    }
    if (!chosen) {
      chosen = {
        x: Math.max(6, Math.min(width - w - 6, item.x + 16)),
        y: Math.max(6, Math.min(height - h - 6, item.y - h - 10)),
        w,
        h,
      };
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

  const width = Math.max(320, container.clientWidth || (mobile ? 354 : 820));
  const height = Math.max(280, container.clientHeight || (mobile ? 316 : 546));
  const cx = width / 2;
  const cy = height / 2 + (mobile ? 4 : 0);
  const rMax = Math.min(width, height) * (mobile ? 0.36 : 0.38) * zoom;
  const dMax = radarScaleMax(objects);
  const rings = ringSet(dMax, mobile);

  const cross = Math.min(width, height) * 0.92;
  const diag = cross * 0.67;

  const ringMarkup = rings.map((ld) => {
    const r = ldToRadius(ld, dMax, rMax);
    const moon = Math.abs(ld - 1) < 0.001;
    const outer = Math.abs(ld - dMax) < 0.001;
    const stroke = moon ? "#38BDF8" : outer ? "rgba(238,242,247,0.15)" : "rgba(238,242,247,0.11)";
    const dash = moon ? 'stroke-dasharray="4 3"' : "";
    const sw = moon ? 1.25 : 1;
    const label = moon ? "1 LD · MOON" : `${ld >= 100 ? Math.round(ld) : ld} LD`;
    const ly = cy - r - 4;
    return `
      <circle cx="${cx}" cy="${cy}" r="${r.toFixed(1)}" fill="none" stroke="${stroke}" stroke-opacity="${moon ? 0.65 : 1}" stroke-width="${sw}" ${dash} />
      <g>
        <rect x="${(cx + 6).toFixed(1)}" y="${(ly - 10).toFixed(1)}" width="${moon ? 72 : 42}" height="13" rx="3" fill="#05070BEB" />
        <text x="${(cx + 10).toFixed(1)}" y="${ly.toFixed(1)}" fill="${moon ? "#38BDF8" : "#738296"}" font-family="JetBrains Mono, ui-monospace, monospace" font-size="${mobile ? 9 : 9.5}" font-weight="${moon ? 500 : 400}">${label}</text>
      </g>
    `;
  }).join("");

  const plotted = objects.map((obj) => {
    const r = ldToRadius(obj.missLd, dMax, rMax);
    const x = cx + r * Math.cos(obj.angle);
    const y = cy + r * Math.sin(obj.angle);
    return { obj, x, y, r };
  });

  const reserved = [
    { x: cx - 22, y: cy - 8, w: 44, h: 28 },
  ];

  const calloutItems = plotted
    .filter(({ obj }) => {
      if (mobile) return obj.key === selectedKey;
      return true;
    })
    .sort((a, b) => calloutPriority(a.obj, selectedKey) - calloutPriority(b.obj, selectedKey))
    .map(({ obj, x, y }) => ({
      obj,
      x,
      y,
      w: mobile ? 118 : 132,
      h: mobile ? 22 : 34,
    }));

  const callouts = placeCallouts(calloutItems, width, height, reserved);
  const calloutKeys = new Set(callouts.map((c) => c.obj.key));

  const moonR = ldToRadius(1, dMax, rMax);
  const moonAngle = -0.55;
  const moonX = cx + moonR * Math.cos(moonAngle);
  const moonY = cy + moonR * Math.sin(moonAngle);

  const occupied = [
    ...reserved,
    ...callouts.map((c) => c.box),
  ];
  const inlineLabels = [];
  for (const { obj, x, y } of plotted) {
    if (calloutKeys.has(obj.key) || mobile) continue;
    const text = `${obj.name} · ${fmt(obj.missLd, 1)} LD`;
    const w = Math.min(150, 8 + text.length * 5.6);
    const h = 12;
    const candidates = [
      { x: x + 8, y: y - 16, anchor: "start" },
      { x: x - 8, y: y - 16, anchor: "end" },
      { x: x + 8, y: y + 14, anchor: "start" },
      { x: x - 8, y: y + 14, anchor: "end" },
      { x: x + 8, y: y - 28, anchor: "start" },
      { x: x - 8, y: y + 26, anchor: "end" },
    ];
    let chosen = null;
    for (const c of candidates) {
      const box = {
        x: c.anchor === "end" ? c.x - w : c.x,
        y: c.y - 10,
        w,
        h,
      };
      if (box.x < 4 || box.y < 4 || box.x + box.w > width - 4 || box.y + box.h > height - 18) continue;
      if (occupied.some((p) => boxesOverlap(box, p, 3))) continue;
      chosen = { ...c, box, text };
      break;
    }
    if (chosen) {
      occupied.push(chosen.box);
      inlineLabels.push({ obj, ...chosen });
    }
  }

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

  const inlineMarkup = inlineLabels.map((lab) => `
    <text x="${lab.x.toFixed(1)}" y="${lab.y.toFixed(1)}" text-anchor="${lab.anchor}" fill="#9BA7B8" font-family="JetBrains Mono, ui-monospace, monospace" font-size="9.5">${escapeHtml(lab.text)}</text>
  `).join("");

  const leaders = callouts.map(({ obj, x, y, box }) => {
    const tx = box.x + (box.x + box.w / 2 < x ? box.w : 0);
    const ty = box.y + box.h / 2;
    const color = markerColor(obj);
    return `<line x1="${x.toFixed(1)}" y1="${y.toFixed(1)}" x2="${tx.toFixed(1)}" y2="${ty.toFixed(1)}" stroke="${color}" stroke-opacity="0.6" />`;
  }).join("");

  const calloutMarkup = callouts.map(({ obj, box }) => {
    const selected = obj.key === selectedKey;
    const dist = unit === "km" ? `${Math.round(obj.missKm).toLocaleString("en-US")} km` : `${fmt(obj.missLd, 2)} LD`;
    const sub = obj.pha ? `${dist} · PHA` : obj.threat === "elevated" ? `${dist} · Elevated` : `${dist} · ${fmt(obj.vKms, 1)} km/s`;
    const titleColor = obj.missLd < 1 ? "#FCA5A5" : obj.pha ? "#FDBA74" : obj.threat === "elevated" ? "#FDE68A" : "#6EE7B7";
    const border = obj.missLd < 1 ? "#F87171B8" : obj.pha ? "#FB923C61" : obj.threat === "elevated" ? "#FBBF2461" : "#34D39961";
    const bg = obj.missLd < 1 && selected ? "#2E1E24F5" : "#131922F5";
    if (mobile) {
      return `
        <g class="radar-callout" data-key="${escapeHtml(obj.key)}">
          <rect x="${box.x}" y="${box.y}" width="${box.w}" height="${box.h}" rx="6" fill="#131922" stroke="#38BDF8" />
          <text x="${box.x + 8}" y="${box.y + 15}" fill="#EEF2F7" font-family="JetBrains Mono, ui-monospace, monospace" font-size="10" font-weight="700">${escapeHtml(obj.name)} · ${fmt(obj.missLd, 2)} LD</text>
        </g>
      `;
    }
    return `
      <g class="radar-callout" data-key="${escapeHtml(obj.key)}">
        <rect x="${box.x}" y="${box.y}" width="${box.w}" height="${box.h}" rx="6" fill="${bg}" stroke="${border}" />
        <text x="${box.x + 10}" y="${box.y + 14}" fill="${titleColor}" font-family="JetBrains Mono, ui-monospace, monospace" font-size="11" font-weight="700">${threatSymbol(obj.threat)} ${escapeHtml(obj.name)}</text>
        <text x="${box.x + 10}" y="${box.y + 27}" fill="#9BA7B8" font-family="JetBrains Mono, ui-monospace, monospace" font-size="10">${escapeHtml(sub)}</text>
      </g>
    `;
  }).join("");

  const empty = objects.length === 0
    ? `<text x="${cx}" y="${cy + 48}" text-anchor="middle" fill="#738296" font-family="JetBrains Mono, ui-monospace, monospace" font-size="11">NO CLOSE APPROACHES REPORTED</text>`
    : "";

  container.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Interactive logarithmic orbital proximity radar">
      <line x1="${cx - cross / 2}" y1="${cy}" x2="${cx + cross / 2}" y2="${cy}" stroke="rgba(238,242,247,0.06)" />
      <line x1="${cx}" y1="${cy - cross / 2}" x2="${cx}" y2="${cy + cross / 2}" stroke="rgba(238,242,247,0.06)" />
      <line x1="${cx - diag / 2}" y1="${cy - diag / 2}" x2="${cx + diag / 2}" y2="${cy + diag / 2}" stroke="rgba(238,242,247,0.04)" />
      <line x1="${cx - diag / 2}" y1="${cy + diag / 2}" x2="${cx + diag / 2}" y2="${cy - diag / 2}" stroke="rgba(238,242,247,0.04)" />
      ${ringMarkup}
      <circle cx="${cx}" cy="${cy}" r="9" fill="#38BDF8" fill-opacity="0.14" />
      <circle cx="${cx}" cy="${cy}" r="5.5" fill="#0EA5E9" stroke="#BAE6FD" stroke-width="1.2" />
      <text x="${cx}" y="${cy + 18}" text-anchor="middle" fill="#7DD3FC" font-family="JetBrains Mono, ui-monospace, monospace" font-size="9" font-weight="500" letter-spacing="0.6">EARTH</text>
      <circle cx="${moonX.toFixed(1)}" cy="${moonY.toFixed(1)}" r="3.2" fill="#CBD5E1" />
      <text x="${(moonX + 6).toFixed(1)}" y="${(moonY - 5).toFixed(1)}" fill="#9BA7B8" font-family="JetBrains Mono, ui-monospace, monospace" font-size="8.5">MOON</text>
      <text x="${cx + 8}" y="${cy - rMax - 8}" fill="#738296" fill-opacity="0.7" font-family="JetBrains Mono, ui-monospace, monospace" font-size="9">0°</text>
      <text x="${cx + rMax + 6}" y="${cy + 3}" fill="#738296" fill-opacity="0.7" font-family="JetBrains Mono, ui-monospace, monospace" font-size="9">90°</text>
      <text x="${cx + 8}" y="${cy + rMax + 14}" fill="#738296" fill-opacity="0.7" font-family="JetBrains Mono, ui-monospace, monospace" font-size="9">180°</text>
      ${leaders}
      ${nodes}
      ${inlineMarkup}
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
