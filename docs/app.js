import {
  classifyDay,
  dailySeries,
  daySummary,
  distanceUnitLabel,
  escapeHtml,
  fmt,
  fmtInt,
  formatDateShort,
  formatDistance,
  formatTimeUtc,
  hallOfFame,
  loadTelemetry,
  objectsForDate,
  proximityFill,
  resolveAssetPaths,
  safeHttpUrl,
  sentryUrl,
  threatLabel,
  threatSymbol,
} from "./lib/data.js";
import { markerPoint, radarScaleMax, renderRadar } from "./lib/radar.js";

const state = {
  objects: [],
  dates: [],
  selectedDate: null,
  selectedKey: null,
  hoverKey: null,
  unit: "ld",
  filter: "all",
  scope: "day",
  search: "",
  sortBy: "distance",
  sortDir: "asc",
  range: "14",
  zoom: 1,
  csvUrl: "./data/asteroids.csv",
  svgUrl: "./assets/radar-today.svg",
  syncedAt: null,
  lastError: null,
  loading: true,
  sheetOpen: false,
  drawerOpen: false,
};

const els = {};

function $(id) {
  return document.getElementById(id);
}

function isMobile() {
  return window.matchMedia("(max-width: 899px)").matches;
}

function dayObjects() {
  return objectsForDate(state.objects, state.selectedDate);
}

function scopedObjects() {
  return state.scope === "archive" ? state.objects : dayObjects();
}

function matchesFilter(obj) {
  if (state.filter === "pha") return obj.pha;
  if (state.filter === "close") return obj.missLd < 5;
  if (state.filter === "sentry") return obj.sentry;
  return true;
}

function matchesSearch(obj) {
  if (!state.search) return true;
  const q = state.search.toLowerCase();
  return obj.name.toLowerCase().includes(q) || obj.id.toLowerCase().includes(q);
}

function visibleObjects() {
  return scopedObjects().filter((o) => matchesFilter(o) && matchesSearch(o));
}

function selectedObject() {
  return state.objects.find((o) => o.key === state.selectedKey) || dayObjects()[0] || null;
}

function badge(kind, compact = false) {
  const map = {
    nominal: ["●", "NOMINAL"],
    elevated: ["◆", "ELEVATED"],
    critical: ["▲", "CRITICAL"],
    pha: ["⬡", "PHA"],
    sentry: ["⌖", "SENTRY"],
  };
  const [sym, label] = map[kind];
  return `<span class="badge ${kind}${compact ? " compact" : ""}"><span class="badge-symbol" aria-hidden="true">${sym}</span>${label}</span>`;
}

function objectBadges(obj, compact = false) {
  const bits = [badge(obj.threat, compact)];
  if (obj.pha) bits.push(badge("pha", compact));
  if (obj.sentry) bits.push(badge("sentry", compact));
  return bits.join("");
}

function threatColor(obj) {
  if (obj.threat === "critical") return "var(--status-critical-text)";
  if (obj.threat === "elevated") return "var(--status-elevated-text)";
  return "var(--status-nominal-text)";
}

function accentForThreat(threat) {
  if (threat === "critical") return "var(--status-critical-accent)";
  if (threat === "elevated") return "var(--status-elevated-accent)";
  return "var(--status-nominal-accent)";
}

function announce(msg) {
  els.liveRegion.textContent = msg;
}

function setBusy(busy) {
  document.body.classList.toggle("is-loading", busy);
  document.body.setAttribute("aria-busy", busy ? "true" : "false");
}

function applyAssetLinks() {
  const paths = resolveAssetPaths();
  state.svgUrl = paths.svg;
  ["linkCsv", "footerCsv"].forEach((id) => {
    if (els[id]) els[id].href = state.csvUrl.startsWith("http") ? state.csvUrl : paths.csv;
  });
  ["linkSvg", "footerSvg", "offlineSvgLink"].forEach((id) => {
    if (els[id]) els[id].href = paths.svg;
  });
}

function renderStatus() {
  const objs = dayObjects();
  const summary = daySummary(objs);
  const threat = state.lastError ? "offline" : summary.threat;
  els.statusPill.className = `status-pill ${threat}`;
  const symbol = threat === "offline" ? "▲" : threatSymbol(summary.threat);
  els.statusPill.querySelector(".status-pill-symbol").textContent = symbol;
  if (state.lastError) {
    els.statusPillText.textContent = "OFFLINE · DATA SYNC FAILED";
  } else if (summary.threat === "critical") {
    const n = objs.filter((o) => o.missLd < 1).length;
    els.statusPillText.textContent = `CRITICAL · ${n} SUB-LUNAR PASS${n === 1 ? "" : "ES"}`;
  } else if (summary.threat === "elevated") {
    els.statusPillText.textContent = `ELEVATED · ${summary.elevated} WATCH OBJECT${summary.elevated === 1 ? "" : "S"}`;
  } else {
    els.statusPillText.textContent = isMobile() ? "NOMINAL" : "NOMINAL · ALL PASSES > 10 LD";
  }

  els.dateLabel.textContent = state.selectedDate ? `${state.selectedDate} UTC` : "— UTC";
  if (els.dateCountMobile) {
    els.dateCountMobile.textContent = objs.length ? `· ${objs.length} NEO` : "";
  }
  const idx = state.dates.indexOf(state.selectedDate);
  els.datePrev.disabled = idx <= 0;
  els.dateNext.disabled = idx < 0 || idx >= state.dates.length - 1;

  els.syncIndicator.classList.toggle("offline", Boolean(state.lastError));
  if (state.lastError) {
    els.syncLabel.textContent = "Offline · sync failed";
  } else if (state.syncedAt) {
    const t = String(state.syncedAt).match(/T(\d{2}:\d{2})/);
    els.syncLabel.textContent = t ? `Synced ${t[1]} UTC` : "Synced";
  } else {
    els.syncLabel.textContent = "Synced";
  }
}

function renderBanner() {
  if (state.lastError || state.loading) {
    els.threatBanner.hidden = true;
    return;
  }
  const objs = dayObjects();
  const summary = daySummary(objs);
  const threat = summary.threat;
  if (threat === "nominal") {
    els.threatBanner.hidden = true;
    els.threatBanner.innerHTML = "";
    return;
  }
  els.threatBanner.hidden = false;
  els.threatBanner.className = `threat-banner ${threat}`;
  let message = "";
  let right = `${state.selectedDate || "—"} · NASA NeoWs Synced`;
  let action = "";
  if (threat === "critical") {
    const target = objs.filter((o) => o.missLd < 1).sort((a, b) => a.missLd - b.missLd)[0];
    message = `Sub-Lunar Pass Detected: ${target.name} at ${fmt(target.missLd, 4)} LD`;
    right = "Priority Alert";
    action = `<button type="button" class="btn-inspect" data-inspect="${escapeHtml(target.key)}">Inspect ${escapeHtml(target.name)} →</button>`;
  } else {
    const closest = summary.closest;
    message = `${summary.pha} PHA${summary.pha === 1 ? "" : "s"} tracked · Closest ${fmt(closest.missLd, 2)} LD`;
    right = `Watchlist Active · ${summary.total} Object${summary.total === 1 ? "" : "s"}`;
  }
  els.threatBanner.innerHTML = `
    <div class="threat-banner-left">
      <span class="sync-dot" style="background:${accentForThreat(threat)}"></span>
      <span class="threat-brand">NEO SENTINEL</span>
      ${badge(threat, true)}
      <span class="threat-msg">${escapeHtml(message)}</span>
    </div>
    <div class="threat-banner-right">
      <span class="threat-meta">${escapeHtml(right)}</span>
      ${action}
    </div>
  `;
}

function renderKpis() {
  const objs = dayObjects();
  const s = daySummary(objs);
  const unit = state.unit;
  els.kpiObjectsValue.textContent = String(s.total);
  els.kpiObjectsSub.textContent = isMobile()
    ? `${s.pha} PHA · ${s.sentry} Sentry`
    : `${state.selectedDate || "—"} UTC · NeoWs Live`;
  els.kpiPhaValue.textContent = `${s.pha} PHA`;
  els.kpiPhaSub.textContent = `${s.sentry} Sentry monitored · ${s.elevated} elevated`;

  if (s.closest) {
    els.kpiClosestValue.textContent = formatDistance(s.closest, unit);
    els.kpiClosestValue.style.color = s.closest.threat === "critical" ? "var(--status-critical-accent)" : "var(--text-primary)";
    els.kpiClosestSub.textContent = isMobile()
      ? s.closest.name
      : `${s.closest.name} · ${fmtInt(s.closest.missKm)} km`;
    els.kpiClosest.classList.toggle("critical-border", s.closest.missLd < 1);
    els.kpiClosest.dataset.key = s.closest.key;
  } else {
    els.kpiClosestValue.textContent = "—";
    els.kpiClosestSub.textContent = "No close approaches";
    els.kpiClosest.classList.remove("critical-border");
  }

  if (s.largest) {
    els.kpiLargestValue.textContent = `${fmt(s.largest.dMax, 1)} m`;
    els.kpiLargestSub.textContent = isMobile()
      ? s.largest.name
      : `${s.largest.name} · ${s.largest.humanDiam || "est. max"}`;
    els.kpiLargest.dataset.key = s.largest.key;
  }
  if (s.fastest) {
    els.kpiPeakValue.textContent = `${fmt(s.fastest.vKms, 2)} km/s`;
    els.kpiPeakSub.textContent = isMobile()
      ? `Mach ${fmt(s.fastest.mach, 1)}`
      : `${s.fastest.name} · Mach ${fmt(s.fastest.mach, 1)}`;
    els.kpiPeak.dataset.key = s.fastest.key;
  }

  const labels = {
    kpiObjects: isMobile() ? "OBJECTS" : "OBJECTS TRACKED",
    kpiClosest: isMobile() ? "CLOSEST" : "CLOSEST APPROACH",
    kpiLargest: isMobile() ? "LARGEST" : "LARGEST MAX DIAMETER",
    kpiPeak: isMobile() ? "PEAK SPEED" : "PEAK RELATIVE VELOCITY",
  };
  Object.entries(labels).forEach(([id, text]) => {
    const lab = els[id]?.querySelector(".kpi-label");
    if (lab) lab.textContent = text;
  });
}

function rulerMarkup(obj, compact) {
  const inside = obj.missLd < 1;
  const scaleMax = Math.max(obj.missLd, 1);
  const logFrac = (ld) => Math.log10(Math.max(ld, 0) + 1) / Math.log10(scaleMax + 1);
  const pct = inside ? Math.max(6, Math.min(94, obj.missLd * 100)) : Math.max(8, Math.min(94, logFrac(obj.missLd) * 100));
  const moonPct = inside ? 100 : Math.max(10, Math.min(90, logFrac(1) * 100));
  const headerRight = inside
    ? `INSIDE LUNAR ORBIT · ${(obj.missLd * 100).toFixed(1)}%`
    : `BEYOND LUNAR ORBIT · ${fmt(obj.missLd, 1)} LD`;
  const labelAlign = pct >= 78 ? "align-end" : pct <= 22 ? "align-start" : "align-center";
  const labelPos = labelAlign === "align-end"
    ? "left:auto;right:0;transform:none;"
    : labelAlign === "align-start"
      ? "left:0;transform:none;"
      : `left:${pct}%;transform:translateX(-50%);`;
  const earthLabel = compact ? "0 LD · Earth" : "EARTH · 0 LD";
  const moonLabel = compact ? "1.0 LD · Moon" : "MOON · 1.00 LD";
  const objLabel = `${fmt(obj.missLd, 2)} LD · ${obj.name}`;
  const moonFoot = inside
    ? `<span class="ruler-foot-moon muted align-end">${moonLabel}</span>`
    : `<span class="ruler-foot-moon muted" style="left:${compact ? Math.max(34, Math.min(52, moonPct + 16)) : Math.max(24, Math.min(42, moonPct + 8))}%">${moonLabel}</span>`;
  const objFoot = inside
    ? `<span class="ruler-foot-obj" style="left:${Math.max(28, Math.min(68, pct))}%;transform:translateX(-50%);color:${threatColor(obj)}">${escapeHtml(objLabel)}</span>`
    : `<span class="ruler-foot-obj align-end" style="color:${threatColor(obj)}">${escapeHtml(objLabel)}</span>`;
  return `
    <div class="ruler-card">
      <div class="card-head">
        <span class="card-kicker">${compact ? "EARTH – MOON PROXIMITY RULER" : "EARTH–MOON PROXIMITY RULER"}</span>
        <span class="mono ${inside ? "critical-text" : "accent-text"}" style="font-size:10px;font-weight:500">${headerRight}</span>
      </div>
      <div class="ruler-track">
        <div class="ruler-fill" style="width:${pct}%;background:${accentForThreat(obj.threat)};opacity:.85"></div>
        <span class="ruler-dot earth-dot"></span>
        <span class="moon-dot" style="left:${moonPct}%"></span>
        <span class="obj-dot" style="left:${pct}%;background:${accentForThreat(obj.threat)}"></span>
        <span class="ruler-obj-label ${labelAlign}" style="${labelPos}color:${threatColor(obj)}">${threatSymbol(obj.threat)} ${fmt(obj.missLd, 2)} LD</span>
      </div>
      <div class="ruler-foot${inside ? " is-inside" : ""}">
        <span class="ruler-foot-earth accent-text">${earthLabel}</span>
        ${moonFoot}
        ${objFoot}
      </div>
    </div>
  `;
}

function scaleMarkup(obj) {
  const span = Math.max(obj.dMax, 1);
  const left = (obj.dMin / span) * 100;
  const width = Math.max(4, ((obj.dMax - obj.dMin) / span) * 100);
  const avg = (obj.dAvg / span) * 100;
  return `
    <div class="scale-card">
      <div class="card-head">
        <span class="card-kicker">DIAMETER UNCERTAINTY &amp; HUMAN SCALE</span>
        <span class="mono accent-text" style="font-size:10px;font-weight:500">AVG ${fmt(obj.dAvg, 1)} m</span>
      </div>
      <div class="diam-track">
        <div class="diam-fill" style="left:${left}%;width:${width}%;background:rgba(56,189,248,.75)"></div>
        <span class="obj-dot" style="left:${avg}%;width:2px;height:12px;border-radius:1px;background:#EEF2F7;border:0"></span>
      </div>
      <div class="ruler-foot">
        <span>${fmt(obj.dMin, 1)} m</span>
        <span>${fmt(obj.dMax, 1)} m</span>
      </div>
      <div class="scale-chips">
        <div class="scale-chip"><span>HEIGHT</span><strong>${escapeHtml(obj.humanDiam || "—")}</strong></div>
        <div class="scale-chip"><span>SPEED</span><strong>~${fmt(obj.concorde, 0)}× Concorde</strong></div>
        <div class="scale-chip"><span>LIGHT-TIME</span><strong>${fmt(obj.lightTimeSec, 2)} sec</strong></div>
      </div>
    </div>
  `;
}

function inspectorMarkup(obj, expanded) {
  if (!obj) return `<p class="muted">No close approaches recorded for this UTC date.</p>`;
  const jpl = safeHttpUrl(obj.jplUrl);
  const distColor = obj.threat === "critical" ? "var(--status-critical-accent)" : threatColor(obj);
  return `
    <div>
      <div class="insp-kicker-row">
        <p class="insp-kicker">${expanded ? "TELEMETRY INSPECTOR DRAWER" : "SELECTED TARGET · TELEMETRY INSPECTOR"}</p>
        <span class="insp-time">${escapeHtml(formatTimeUtc(obj.datetime))}</span>
      </div>
      <div class="insp-title-row">
        <h2 class="insp-name">${escapeHtml(obj.name)}</h2>
        ${expanded ? `<span class="mono muted" style="font-size:10px">NASA JPL ID ${escapeHtml(obj.id)}</span>` : ""}
      </div>
      <p class="insp-meta">NASA JPL ID: ${escapeHtml(obj.id)} · Orbiting: ${escapeHtml(obj.orbiting)} · Close Approach ${escapeHtml(obj.date)}</p>
      <div class="badge-row" style="margin-top:8px">${objectBadges(obj, expanded)}</div>
    </div>
    <div class="metric-grid">
      <div class="metric-cell">
        <span class="metric-label">MISS DISTANCE</span>
        <strong class="metric-value" style="color:${distColor}">${formatDistance(obj, state.unit)}</strong>
        <span class="metric-sub">${fmtInt(obj.missKm)} km · ${fmt(obj.missAu, 6)} AU</span>
      </div>
      <div class="metric-cell">
        <span class="metric-label">EST. DIAMETER</span>
        <strong class="metric-value">${fmt(obj.dMin, 1)} – ${fmt(obj.dMax, 1)} m</strong>
        <span class="metric-sub">Avg ${fmt(obj.dAvg, 1)} m · albedo 0.05–0.25</span>
      </div>
      <div class="metric-cell">
        <span class="metric-label">RELATIVE VELOCITY</span>
        <strong class="metric-value">${fmt(obj.vKms, 4)} km/s</strong>
        <span class="metric-sub">${fmtInt(obj.vKmh)} km/h · Mach ${fmt(obj.mach, 1)}</span>
      </div>
      <div class="metric-cell">
        <span class="metric-label">ABS. MAGNITUDE (H)</span>
        <strong class="metric-value">H = ${fmt(obj.h, 3)}</strong>
        <span class="metric-sub">${obj.sentry ? "Sentry Monitored" : "Not on Sentry"} · ${escapeHtml(obj.orbiting)}</span>
      </div>
    </div>
    ${rulerMarkup(obj, false)}
    ${scaleMarkup(obj)}
    ${obj.sentry ? `
      <div class="sentry-note">
        <strong>⌖ JPL SENTRY TABLE ACTIVE</strong>
        <p>Active monitoring · exact miss ${fmt(obj.missLd, 4)} LD · H = ${fmt(obj.h, 3)}</p>
        <a class="btn-sentry" href="${escapeHtml(sentryUrl(obj))}" target="_blank" rel="noopener noreferrer">View Official Assessment ↗</a>
      </div>` : ""}
    <div class="insp-actions">
      ${jpl ? `<a class="btn-jpl" href="${escapeHtml(jpl)}" target="_blank" rel="noopener noreferrer">Open Official NASA JPL SBDB Entry ↗</a>` : `<p class="muted">Official JPL URL unavailable for this entry.</p>`}
      ${expanded ? "" : `<button type="button" class="btn-expand" id="expandInspector">Expand Inspector</button>`}
    </div>
  `;
}

function renderInspector() {
  const obj = selectedObject();
  els.inspectorBody.innerHTML = inspectorMarkup(obj, false);
  const expand = $("expandInspector");
  if (expand) expand.addEventListener("click", () => openDrawer());
}

function renderRadarPanel() {
  const objs = dayObjects();
  const dMax = radarScaleMax(objs);
  els.radarScaleChip.textContent = `LOG₁₀ · 0–${Math.round(dMax)} LD`;
  const inside = objs.filter((o) => o.missLd < 1).length;
  if (inside) {
    els.insideMoonPill.hidden = false;
    els.insideMoonPill.textContent = `${inside} INSIDE MOON`;
  } else {
    els.insideMoonPill.hidden = true;
  }
  renderRadar(els.radarContainer, {
    objects: objs,
    selectedKey: state.selectedKey,
    hoverKey: state.hoverKey,
    filterFn: (obj) => matchesFilter(obj) && matchesSearch(obj),
    zoom: state.zoom,
    mobile: isMobile(),
    unit: state.unit,
  });
  const sel = selectedObject();
  els.radarEpoch.textContent = `EPOCH: ${state.selectedDate || "—"} 12:00 UTC · GEOCENTRIC ECLIPTIC`;
  if (els.radarFooterMobile) {
    els.radarFooterMobile.textContent = state.selectedDate ? `${state.selectedDate} UTC` : "EPOCH —";
  }
  const lockedText = sel
    ? `LOCKED TARGET: ${sel.name} · ${formatDistance(sel, state.unit)}`
    : "LOCKED TARGET: —";
  els.radarLocked.textContent = lockedText;
  els.radarLocked.style.color = sel ? threatColor(sel) : "var(--text-muted)";
  if (els.radarFooterLocked) {
    els.radarFooterLocked.textContent = lockedText;
    els.radarFooterLocked.style.color = sel ? threatColor(sel) : "var(--text-muted)";
  }
  const minLd = objs.length ? Math.min(...objs.map((o) => o.missLd)) : 0;
  const maxLd = objs.length ? Math.max(...objs.map((o) => o.missLd)) : 0;
  els.radarFooterLeft.textContent = objs.length
    ? `${state.selectedDate || "—"} · ${objs.length} plotted · ${fmt(minLd, 2)}–${fmt(maxLd, 2)} LD`
    : "No objects plotted for this epoch";
  els.zoomResetPct.textContent = `${Math.round(state.zoom * 100)}%`;
  bindRadarNodes();
}

function bindRadarNodes() {
  els.radarContainer.querySelectorAll(".neo-node, .radar-callout").forEach((node) => {
    const key = node.getAttribute("data-key");
    node.addEventListener("mouseenter", () => {
      state.hoverKey = key;
      highlightCross(key);
      showHud(key);
    });
    node.addEventListener("mouseleave", () => {
      state.hoverKey = null;
      highlightCross(null);
      hideHud();
    });
    node.addEventListener("click", (ev) => {
      ev.preventDefault();
      selectObject(key, { openSheet: isMobile() });
    });
    node.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        selectObject(key, { openSheet: isMobile(), openDrawer: !isMobile() && ev.key === "Enter" });
      }
    });
  });
}

function showHud(key) {
  if (isMobile()) return;
  const obj = state.objects.find((o) => o.key === key);
  if (!obj) return;
  const pt = markerPoint(els.radarContainer, key);
  els.radarHud.hidden = false;
  els.radarHud.innerHTML = `
    <div class="hud-top">
      <p class="hud-name">${escapeHtml(obj.name)}</p>
      <span class="hud-flag">${obj.missLd < 1 ? "SUB-LUNAR PASS" : threatLabel(obj.threat)}</span>
    </div>
    <div class="badge-row" style="margin-top:8px">${objectBadges(obj, true)}</div>
    <div class="hud-rule"></div>
    <div class="hud-row"><span>MISS DIST.</span><strong style="color:${threatColor(obj)}">${fmt(obj.missLd, 4)} LD</strong><small>(${fmtInt(obj.missKm)} km)</small></div>
    <div class="hud-row"><span>VELOCITY</span><strong>${fmt(obj.vKms, 2)} km/s</strong><small>(Mach ${fmt(obj.mach, 1)})</small></div>
    <div class="hud-row"><span>DIAMETER</span><strong>${fmt(obj.dMin, 0)}–${fmt(obj.dMax, 0)} m</strong><small>(avg ${fmt(obj.dAvg, 0)} m)</small></div>
    <div class="hud-foot"><span>Click to lock inspector</span><span class="mono">ENTER ↵</span></div>
  `;
  const well = els.radarWell.getBoundingClientRect();
  let left = (pt?.x || 40) + 16;
  let top = (pt?.y || 40) - 20;
  if (left + 300 > well.width) left = (pt?.x || 40) - 312;
  if (top + 210 > well.height - 8) top = Math.max(8, (pt?.y || 40) - 220);
  els.radarHud.style.left = `${Math.max(8, left)}px`;
  els.radarHud.style.top = `${Math.max(8, top)}px`;
}

function hideHud() {
  els.radarHud.hidden = true;
}

function highlightCross(key) {
  document.querySelectorAll("[data-row-key]").forEach((row) => {
    row.classList.toggle("cross", Boolean(key) && row.getAttribute("data-row-key") === key);
  });
}

function sortObjects(items) {
  const dir = state.sortDir === "asc" ? 1 : -1;
  return [...items].sort((a, b) => {
    switch (state.sortBy) {
      case "name":
        return dir * a.name.localeCompare(b.name);
      case "threat": {
        const rank = { critical: 0, elevated: 1, nominal: 2 };
        return dir * (rank[a.threat] - rank[b.threat] || a.missLd - b.missLd);
      }
      case "velocity":
        return dir * (a.vKms - b.vKms);
      case "diameter":
        return dir * (a.dMax - b.dMax);
      case "approach":
        return dir * a.datetime.localeCompare(b.datetime);
      case "distance":
      default:
        return dir * (a.missLd - b.missLd);
    }
  });
}

function renderCatalog() {
  const scoped = scopedObjects();
  const visible = sortObjects(visibleObjects());
  els.scopeDayCount.textContent = String(dayObjects().length);
  els.scopeArchiveCount.textContent = String(state.objects.length);
  els.countAll.textContent = String(scoped.length);
  els.countPha.textContent = String(scoped.filter((o) => o.pha).length);
  els.countClose.textContent = String(scoped.filter((o) => o.missLd < 5).length);
  els.countSentry.textContent = String(scoped.filter((o) => o.sentry).length);
  els.mobileCatalogMeta.textContent = `${visible.length} of ${scoped.length}`;
  if (els.mobileCatalogSort) {
    els.mobileCatalogSort.textContent = state.sortBy === "distance" && state.sortDir === "asc"
      ? "By proximity"
      : `By ${state.sortBy}`;
  }

  document.querySelectorAll(".filter-pill").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.filter === state.filter);
  });
  els.scopeDay.classList.toggle("active", state.scope === "day");
  els.scopeArchive.classList.toggle("active", state.scope === "archive");

  document.querySelectorAll(".sort-btn").forEach((btn) => {
    const active = btn.dataset.sort === state.sortBy;
    btn.classList.toggle("active", active);
    const th = btn.closest("th");
    if (th) th.setAttribute("aria-sort", active ? (state.sortDir === "asc" ? "ascending" : "descending") : "none");
    const ind = btn.querySelector(".sort-ind");
    if (active) {
      if (ind) ind.textContent = state.sortDir === "asc" ? "↑" : "↓";
      else btn.insertAdjacentHTML("beforeend", ` <span class="sort-ind">${state.sortDir === "asc" ? "↑" : "↓"}</span>`);
    } else if (ind) {
      ind.remove();
    }
  });

  const empty = visible.length === 0;
  els.emptyFilter.hidden = !empty;
  if (empty) {
    const reason = state.filter === "pha"
      ? `No PHA approaches recorded on ${state.selectedDate} UTC`
      : "No matching objects for the current filters";
    els.emptyTitle.textContent = reason;
    els.emptyDetail.textContent = `Active filter hides ${scoped.length} remaining orbital pass${scoped.length === 1 ? "" : "es"}.`;
  }

  els.catalogBody.innerHTML = visible.map((obj) => {
    const selected = obj.key === state.selectedKey;
    return `
      <tr class="${selected ? "selected" : ""}" data-row-key="${escapeHtml(obj.key)}" tabindex="0">
        <td>
          <span class="obj-name">${escapeHtml(obj.name)}</span>
          <span class="obj-sub">ID ${escapeHtml(obj.id)} · ${escapeHtml(obj.orbiting)}${selected ? " · Selected" : ""}</span>
        </td>
        <td><div class="badge-row">${objectBadges(obj)}</div></td>
        <td>
          <span class="dist-val" style="color:${threatColor(obj)}">${formatDistance(obj, state.unit)}</span>
          <span class="mini-bar" aria-hidden="true"><i style="width:${proximityFill(obj.missLd)};background:${accentForThreat(obj.threat)}"></i></span>
          <span class="dist-sub">${fmtInt(obj.missKm)} km · ${fmt(obj.missAu, 4)} AU</span>
        </td>
        <td class="num">
          <span class="vel-val">${fmt(obj.vKms, 4)} km/s</span>
          <span class="vel-sub">Mach ${fmt(obj.mach, 1)}</span>
        </td>
        <td class="num">
          <span class="diam-val">${fmt(obj.dMin, 1)} – ${fmt(obj.dMax, 1)} m</span>
          <span class="diam-sub">${escapeHtml(obj.humanDiam || "")}</span>
        </td>
        <td class="num">
          <span class="appr-val">${escapeHtml(formatTimeUtc(obj.datetime))}</span>
          <span class="appr-sub">H = ${fmt(obj.h, 3)}</span>
        </td>
      </tr>
    `;
  }).join("");

  els.catalogBody.querySelectorAll("tr[data-row-key]").forEach((row) => {
    const key = row.getAttribute("data-row-key");
    row.addEventListener("click", () => selectObject(key));
    row.addEventListener("mouseenter", () => {
      state.hoverKey = key;
      renderRadarPanel();
    });
    row.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") selectObject(key);
    });
  });

  els.mobileCards.innerHTML = visible.map((obj) => {
    const selected = obj.key === state.selectedKey;
    return `
      <button type="button" class="tel-card${selected ? " selected" : ""}" data-row-key="${escapeHtml(obj.key)}">
        <div class="tel-head">
          <span class="tel-name">${escapeHtml(obj.name)}</span>
          <div class="badge-row">${objectBadges(obj, true)}</div>
        </div>
        <div class="tel-metrics">
          <div>
            <span>MISS DIST</span>
            <strong style="color:${threatColor(obj)}">${formatDistance(obj, state.unit)}</strong>
            <div class="prox-bar"><i style="width:${proximityFill(obj.missLd)};background:${accentForThreat(obj.threat)}"></i></div>
          </div>
          <div>
            <span>VELOCITY</span>
            <strong>${fmt(obj.vKms, 2)} km/s</strong>
            <small>Mach ${fmt(obj.mach, 1)}</small>
          </div>
          <div>
            <span>EST. DIAMETER</span>
            <strong>${fmt(obj.dAvg, 1)} m</strong>
            <small>${fmt(obj.dMin, 0)}–${fmt(obj.dMax, 0)} m</small>
          </div>
        </div>
        <div class="tel-foot">
          <span>${escapeHtml(formatTimeUtc(obj.datetime))} · ${escapeHtml(obj.humanDiam || "")}</span>
          <span class="tel-inspect">Inspect →</span>
        </div>
      </button>
    `;
  }).join("");

  els.mobileCards.querySelectorAll(".tel-card").forEach((card) => {
    card.addEventListener("click", () => selectObject(card.getAttribute("data-row-key"), { openSheet: true }));
  });
}

function addUtcDays(iso, delta) {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + delta);
  return d.toISOString().slice(0, 10);
}

function utcDaySpan(start, end) {
  return Math.round((new Date(`${end}T00:00:00Z`) - new Date(`${start}T00:00:00Z`)) / 86400000) + 1;
}

function calendarWindow(series, range, latestDate) {
  const recorded = new Map(series.map((d) => [d.date, d]));
  const end = latestDate || series[series.length - 1]?.date;
  if (!end) return [];
  let start;
  if (range === "all") {
    start = series[0]?.date || end;
  } else {
    start = addUtcDays(end, -(Number(range) - 1));
  }
  const days = [];
  const span = Math.max(1, utcDaySpan(start, end));
  for (let i = 0; i < span; i += 1) {
    const date = addUtcDays(start, i);
    const hit = recorded.get(date);
    days.push(hit ? { ...hit, recorded: true } : { date, total: 0, pha: 0, minLd: null, closest: null, recorded: false });
  }
  return days;
}

function renderTrends() {
  const series = dailySeries(state.objects);
  if (!series.length) {
    els.trendChart.innerHTML = `<p class="muted" style="padding:16px">No historical data yet.</p>`;
    if (els.trendArchiveNote) els.trendArchiveNote.hidden = true;
    return;
  }
  const latestDate = state.dates[state.dates.length - 1] || series[series.length - 1].date;
  const windowed = calendarWindow(series, state.range, latestDate);
  const recordedDays = windowed.filter((d) => d.recorded);
  const rangeLabel = state.range === "all" ? "Full Archive" : `${state.range}-Day`;
  els.trendsTitle.textContent = `${rangeLabel} Orbital Flux & Minimum Miss Distance`;
  if (els.trendArchiveNote) {
    const sparse = recordedDays.length < windowed.length;
    els.trendArchiveNote.hidden = !sparse;
    els.trendArchiveNote.textContent = sparse
      ? `Archive growing daily · ${recordedDays.length} day${recordedDays.length === 1 ? "" : "s"} recorded`
      : "";
  }

  const w = Math.max(640, els.trendChart.clientWidth || 1200);
  const h = 236;
  const padL = 36;
  const padR = 46;
  const padT = 28;
  const padB = 36;
  const chartW = w - padL - padR;
  const chartH = h - padT - padB;
  const maxCount = Math.max(4, ...recordedDays.map((d) => d.total), 1);
  const maxLd = Math.max(10, ...recordedDays.map((d) => d.minLd), 1);
  const slot = chartW / Math.max(windowed.length, 1);
  const originX = padL;
  const barW = Math.max(6, Math.min(28, slot * 0.46));
  const showAllDates = slot >= 34;
  const dateStep = showAllDates ? 1 : Math.ceil(36 / Math.max(slot, 1));

  const yLd = (v) => padT + chartH - (v / maxLd) * chartH;

  const slots = windowed.map((d, i) => {
    const cx = originX + i * slot + slot / 2;
    const x = cx - barW / 2;
    const current = d.date === state.selectedDate;
    const label = formatDateShort(d.date);
    const showDate = d.recorded || current || i % dateStep === 0 || i === windowed.length - 1;
    if (!d.recorded) {
      return `
        <g class="trend-slot empty" aria-hidden="true">
          <line x1="${cx.toFixed(1)}" y1="${(padT + chartH - 10).toFixed(1)}" x2="${cx.toFixed(1)}" y2="${(padT + chartH).toFixed(1)}" stroke="rgba(238,242,247,0.16)" stroke-dasharray="2 3" />
          ${showDate ? `<text x="${cx.toFixed(1)}" y="${h - 12}" text-anchor="middle" fill="#738296" fill-opacity="0.72" font-family="JetBrains Mono, ui-monospace, monospace" font-size="9">${escapeHtml(label)}</text>` : ""}
        </g>
      `;
    }
    const neoH = ((d.total - d.pha) / maxCount) * chartH;
    const phaH = (d.pha / maxCount) * chartH;
    const yNeo = padT + chartH - neoH - phaH;
    const yPha = padT + chartH - phaH;
    const miss = `${fmt(d.minLd, 2)} LD`;
    const pillW = Math.max(52, miss.length * 6.1 + 10);
    return `
      <g class="trend-day" data-date="${escapeHtml(d.date)}" tabindex="0" role="button" aria-label="${escapeHtml(d.date)} ${d.total} objects, closest ${fmt(d.minLd, 2)} LD">
        <rect x="${x.toFixed(1)}" y="${yNeo.toFixed(1)}" width="${barW.toFixed(1)}" height="${Math.max(neoH, 0).toFixed(1)}" rx="2" fill="#38BDF8" fill-opacity="0.85" />
        ${d.pha ? `<rect x="${x.toFixed(1)}" y="${yPha.toFixed(1)}" width="${barW.toFixed(1)}" height="${phaH.toFixed(1)}" rx="2" fill="#FB923C" fill-opacity="0.85" />` : ""}
        <rect x="${(cx - pillW / 2).toFixed(1)}" y="${Math.max(6, yLd(d.minLd) - 22).toFixed(1)}" width="${pillW.toFixed(1)}" height="15" rx="7.5" fill="#2E1E24" stroke="#F8717180" />
        <text x="${cx.toFixed(1)}" y="${Math.max(17, yLd(d.minLd) - 11).toFixed(1)}" text-anchor="middle" fill="#FCA5A5" font-family="JetBrains Mono, ui-monospace, monospace" font-size="9">${escapeHtml(miss)}</text>
        ${current
          ? `<rect x="${(cx - 28).toFixed(1)}" y="${h - 24}" width="56" height="16" rx="8" fill="#38BDF8" /><text x="${cx.toFixed(1)}" y="${h - 12}" text-anchor="middle" fill="#05070B" font-family="JetBrains Mono, ui-monospace, monospace" font-size="9.5" font-weight="700">${escapeHtml(label)} ●</text>`
          : `<text x="${cx.toFixed(1)}" y="${h - 12}" text-anchor="middle" fill="#738296" font-family="JetBrains Mono, ui-monospace, monospace" font-size="9.5">${escapeHtml(label)}</text>`}
      </g>
    `;
  }).join("");

  const activePts = windowed
    .map((d, i) => (d.recorded ? { d, i } : null))
    .filter(Boolean);
  const pts = activePts.map(({ d, i }) => {
    const x = originX + i * slot + slot / 2;
    return `${x.toFixed(1)},${yLd(d.minLd).toFixed(1)}`;
  });
  const dots = activePts.map(({ d, i }) => {
    const x = originX + i * slot + slot / 2;
    return `<circle cx="${x.toFixed(1)}" cy="${yLd(d.minLd).toFixed(1)}" r="3" fill="#F87171" />`;
  }).join("");

  els.trendChart.innerHTML = `
    <svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid meet">
      ${[0, 0.33, 0.66, 1].map((f) => {
        const y = padT + chartH * (1 - f);
        return `<text x="${padL - 6}" y="${y + 3}" text-anchor="end" fill="#738296" font-family="JetBrains Mono, ui-monospace, monospace" font-size="9.5">${Math.round(maxCount * f)}</text>
          <text x="${w - padR + 6}" y="${y + 3}" fill="#FCA5A5" fill-opacity="0.75" font-family="JetBrains Mono, ui-monospace, monospace" font-size="9.5">${fmt(maxLd * f, 0)} LD</text>`;
      }).join("")}
      <line x1="${padL}" y1="${padT + chartH}" x2="${w - padR}" y2="${padT + chartH}" stroke="rgba(238,242,247,0.11)" />
      ${slots}
      ${pts.length > 1 ? `<polyline points="${pts.join(" ")}" fill="none" stroke="#F87171" stroke-width="1.6" />` : ""}
      ${dots}
    </svg>
  `;

  els.trendChart.querySelectorAll(".trend-day").forEach((g) => {
    const date = g.getAttribute("data-date");
    const day = windowed.find((d) => d.date === date);
    g.addEventListener("click", () => setDate(date));
    g.addEventListener("mousemove", (ev) => {
      els.chartTooltip.hidden = false;
      els.chartTooltip.innerHTML = `${escapeHtml(date)}<br>${day.total} NEO · ${day.pha} PHA<br>Min ${fmt(day.minLd, 4)} LD · ${escapeHtml(day.closest?.name || "")}`;
      els.chartTooltip.style.left = `${ev.clientX + 12}px`;
      els.chartTooltip.style.top = `${ev.clientY + 12}px`;
    });
    g.addEventListener("mouseleave", () => {
      els.chartTooltip.hidden = true;
    });
  });
}

function hofCard(label, badgeKind, value, color, obj, meta) {
  if (!obj) {
    return `
      <button type="button" class="hof-card" disabled>
        <div class="hof-card-top"><span class="hof-label">${escapeHtml(label)}</span></div>
        <div class="hof-value muted">— ${label.includes("PHA") ? "LD" : ""}</div>
        <div class="hof-foot"><span class="hof-card-meta">No qualifying record yet</span></div>
      </button>
    `;
  }
  return `
    <button type="button" class="hof-card" data-key="${escapeHtml(obj.key)}">
      <div class="hof-card-top"><span class="hof-label">${escapeHtml(label)}</span>${badge(badgeKind, true)}</div>
      <div class="hof-value" style="color:${color}">${value}</div>
      <div class="hof-foot"><span class="hof-name">${escapeHtml(obj.name)}</span><span class="hof-card-meta">${escapeHtml(meta)}</span></div>
    </button>
  `;
}

function renderHof() {
  const rec = hallOfFame(state.objects);
  els.hofMeta.textContent = isMobile()
    ? `Archive · ${state.objects.length} records`
    : `Archive span: ${state.objects.length} objects tracked · Click any extreme to inspect`;
  if (isMobile()) {
    els.hofGrid.innerHTML = [
      hofCard("CLOSEST PASS", rec.closest?.threat || "nominal", rec.closest ? formatDistance(rec.closest, state.unit) : "—", rec.closest?.threat === "critical" ? "var(--status-critical-text)" : "var(--text-primary)", rec.closest, rec.closest ? `${formatDateShort(rec.closest.date)}` : ""),
      hofCard("LARGEST BODY", "nominal", rec.largest ? `${fmt(rec.largest.dMax, 1)} m` : "—", "var(--text-primary)", rec.largest, rec.largest ? formatDateShort(rec.largest.date) : ""),
      hofCard("PEAK VELOCITY", "nominal", rec.fastest ? `${fmt(rec.fastest.vKms, 2)} km/s` : "—", "var(--accent-telemetry)", rec.fastest, rec.fastest ? `M ${fmt(rec.fastest.mach, 0)}` : ""),
      rec.sentry
        ? hofCard("SENTRY WATCH", "sentry", `H = ${fmt(rec.sentry.h, 2)}`, "var(--status-sentry-text)", rec.sentry, "Active")
        : hofCard("CLOSEST PHA", "pha", rec.closestPha ? formatDistance(rec.closestPha, state.unit) : "— LD", "var(--status-pha-accent)", rec.closestPha, rec.closestPha ? formatDateShort(rec.closestPha.date) : "No PHA approaches recorded yet"),
    ].join("");
  } else {
    els.hofGrid.innerHTML = [
      hofCard("CLOSEST APPROACH", rec.closest?.threat || "nominal", rec.closest ? formatDistance(rec.closest, state.unit) : "—", rec.closest?.threat === "critical" ? "var(--status-critical-accent)" : "var(--text-primary)", rec.closest, rec.closest ? `${fmtInt(rec.closest.missKm)} km · ${rec.closest.date}` : ""),
      hofCard("CLOSEST PHA", "pha", rec.closestPha ? formatDistance(rec.closestPha, state.unit) : "— LD", "var(--status-pha-accent)", rec.closestPha, rec.closestPha ? rec.closestPha.date : "No PHA approaches recorded yet"),
      hofCard("LARGEST ESTIMATED", rec.largest?.threat || "nominal", rec.largest ? `${fmt(rec.largest.dMax, 1)} m` : "—", "var(--text-primary)", rec.largest, rec.largest ? `${rec.largest.humanDiam} · ${rec.largest.date}` : ""),
      hofCard("FASTEST RECORDED", rec.fastest?.threat || "nominal", rec.fastest ? `${fmt(rec.fastest.vKms, 4)} km/s` : "—", "var(--accent-telemetry)", rec.fastest, rec.fastest ? `Mach ${fmt(rec.fastest.mach, 1)} · ${rec.fastest.date}` : ""),
    ].join("");
  }
  els.hofGrid.querySelectorAll(".hof-card[data-key]").forEach((card) => {
    card.addEventListener("click", () => {
      const obj = state.objects.find((o) => o.key === card.dataset.key);
      if (!obj) return;
      if (obj.date !== state.selectedDate) setDate(obj.date, obj.key);
      else selectObject(obj.key, { openSheet: isMobile() });
    });
  });
}

function renderAll() {
  renderStatus();
  renderBanner();
  renderKpis();
  renderRadarPanel();
  renderInspector();
  renderTrends();
  renderCatalog();
  renderHof();
}

function selectObject(key, opts = {}) {
  const obj = state.objects.find((o) => o.key === key);
  if (!obj) return;
  if (obj.date !== state.selectedDate && state.scope !== "archive") {
    state.selectedDate = obj.date;
  }
  state.selectedKey = key;
  renderAll();
  announce(`Selected ${obj.name}`);
  if (opts.openSheet && isMobile()) openSheet();
  if (opts.openDrawer && !isMobile()) openDrawer();
}

function setDate(date, key) {
  if (!state.dates.includes(date)) return;
  state.selectedDate = date;
  const objs = dayObjects().slice().sort((a, b) => a.missLd - b.missLd);
  state.selectedKey = key && objs.some((o) => o.key === key) ? key : (objs[0]?.key || null);
  renderAll();
}

function openDrawer() {
  const obj = selectedObject();
  if (!obj) return;
  state.drawerOpen = true;
  els.detailDrawer.hidden = false;
  els.drawerScrim.hidden = false;
  els.drawerBody.innerHTML = `
    <button type="button" class="drawer-esc" id="closeDrawer">ESC ×</button>
    <div id="drawerTitle">${inspectorMarkup(obj, true)}</div>
  `;
  $("closeDrawer").addEventListener("click", closeDrawer);
  $("closeDrawer").focus();
  document.body.style.overflow = "hidden";
}

function closeDrawer() {
  state.drawerOpen = false;
  els.detailDrawer.hidden = true;
  els.drawerScrim.hidden = true;
  document.body.style.overflow = "";
}

function sheetMarkup(obj) {
  const jpl = safeHttpUrl(obj.jplUrl);
  return `
    <div class="sheet-head">
      <p class="sheet-kicker">OBJECT INSPECTOR</p>
      <h2 class="sheet-title" id="sheetTitle">${escapeHtml(obj.name)}</h2>
      <p class="sheet-sub">Close Approach · ${escapeHtml(obj.date)} at ${escapeHtml(formatTimeUtc(obj.datetime))}</p>
      <button type="button" class="sheet-close" id="closeSheet" aria-label="Close inspector">×</button>
      <div class="badge-row">${objectBadges(obj)}</div>
    </div>
    <div class="sheet-details">
      <div class="metric-grid">
        <div class="metric-cell">
          <span class="metric-label">MISS DISTANCE</span>
          <strong class="metric-value" style="color:${threatColor(obj)}">${fmt(obj.missLd, 4)} LD</strong>
          <span class="metric-sub">${fmtInt(obj.missKm)} km</span>
          <span class="metric-sub">${fmt(obj.missAu, 6)} AU</span>
        </div>
        <div class="metric-cell">
          <span class="metric-label">EST. DIAMETER</span>
          <strong class="metric-value">${fmt(obj.dMin, 1)} – ${fmt(obj.dMax, 1)} m</strong>
          <span class="metric-sub">Mean: ${fmt(obj.dAvg, 1)} m</span>
          <span class="metric-sub">Albedo est. 0.14</span>
        </div>
        <div class="metric-cell">
          <span class="metric-label">REL. VELOCITY</span>
          <strong class="metric-value">${fmt(obj.vKms, 4)} km/s</strong>
          <span class="metric-sub accent-text">Mach ${fmt(obj.mach, 1)}</span>
          <span class="metric-sub">${fmtInt(obj.vKmh)} km/h</span>
        </div>
        <div class="metric-cell">
          <span class="metric-label">ABS. MAGNITUDE</span>
          <strong class="metric-value sentry-text">H = ${fmt(obj.h, 3)}</strong>
          <span class="metric-sub ${obj.sentry ? "sentry-text" : ""}">${obj.sentry ? "Sentry Monitored" : "Not on Sentry"}</span>
          <span class="metric-sub">Orbit: ${escapeHtml(obj.orbiting)} NEO</span>
        </div>
      </div>
      ${rulerMarkup(obj, true)}
      <div class="scale-card">
        <div class="card-head"><span class="card-kicker">HUMAN-SCALE CONTEXT</span></div>
        <div class="scale-chips">
          <div class="scale-chip"><strong>${escapeHtml((obj.humanDiam || "—").split(" ").slice(0, 1).join(" "))}</strong><span>${escapeHtml((obj.humanDiam || "").replace(/^~\S+\s*/, "") || "Diameter")}</span></div>
          <div class="scale-chip"><strong class="accent-text">~${fmt(obj.concorde, 0)}×</strong><span>Concorde</span></div>
          <div class="scale-chip"><strong>${fmt(obj.lightTimeSec, 2)} s</strong><span>Light-time</span></div>
        </div>
      </div>
    </div>
    <div class="sheet-cta">
      ${jpl ? `<a class="btn-jpl" href="${escapeHtml(jpl)}" target="_blank" rel="noopener noreferrer">Open Official NASA JPL Entry ↗</a>` : ""}
    </div>
  `;
}

function openSheet() {
  const obj = selectedObject();
  if (!obj) return;
  state.sheetOpen = true;
  els.bottomSheet.hidden = false;
  els.sheetScrim.hidden = false;
  els.sheetBody.innerHTML = sheetMarkup(obj);
  $("closeSheet").addEventListener("click", closeSheet);
  $("closeSheet").focus();
  document.body.style.overflow = "hidden";
}

function closeSheet() {
  state.sheetOpen = false;
  els.bottomSheet.hidden = true;
  els.sheetScrim.hidden = true;
  document.body.style.overflow = "";
}

function cycleSelection(dir) {
  const objs = dayObjects().slice().sort((a, b) => a.missLd - b.missLd);
  if (!objs.length) return;
  const idx = Math.max(0, objs.findIndex((o) => o.key === state.selectedKey));
  const next = objs[(idx + dir + objs.length) % objs.length];
  selectObject(next.key);
}

function bindUi() {
  els.datePrev.addEventListener("click", () => {
    const idx = state.dates.indexOf(state.selectedDate);
    if (idx > 0) setDate(state.dates[idx - 1]);
  });
  els.dateNext.addEventListener("click", () => {
    const idx = state.dates.indexOf(state.selectedDate);
    if (idx >= 0 && idx < state.dates.length - 1) setDate(state.dates[idx + 1]);
  });
  els.searchInput.addEventListener("input", (ev) => {
    state.search = ev.target.value.trim();
    renderCatalog();
    renderRadarPanel();
  });
  document.querySelectorAll(".filter-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.filter = btn.dataset.filter;
      renderCatalog();
      renderRadarPanel();
    });
  });
  document.querySelectorAll(".unit-switch button").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.unit = btn.dataset.unit;
      document.querySelectorAll(".unit-switch button").forEach((b) => {
        const on = b === btn;
        b.classList.toggle("active", on);
        b.setAttribute("aria-checked", on ? "true" : "false");
      });
      renderAll();
    });
  });
  document.querySelectorAll(".range-switch button").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.range = btn.dataset.range;
      document.querySelectorAll(".range-switch button").forEach((b) => {
        const on = b === btn;
        b.classList.toggle("active", on);
        b.setAttribute("aria-checked", on ? "true" : "false");
      });
      renderTrends();
    });
  });
  els.scopeDay.addEventListener("click", () => {
    state.scope = "day";
    renderCatalog();
  });
  els.scopeArchive.addEventListener("click", () => {
    state.scope = "archive";
    renderCatalog();
  });
  document.querySelectorAll(".sort-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (state.sortBy === btn.dataset.sort) state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
      else {
        state.sortBy = btn.dataset.sort;
        state.sortDir = btn.dataset.sort === "distance" || btn.dataset.sort === "name" ? "asc" : "desc";
      }
      renderCatalog();
    });
  });
  els.clearFilters.addEventListener("click", () => {
    state.filter = "all";
    state.search = "";
    els.searchInput.value = "";
    renderCatalog();
    renderRadarPanel();
  });
  els.retrySync.addEventListener("click", () => init());
  els.zoomIn.addEventListener("click", () => {
    state.zoom = Math.min(2.5, +(state.zoom + 0.25).toFixed(2));
    renderRadarPanel();
  });
  els.zoomOut.addEventListener("click", () => {
    state.zoom = Math.max(0.75, +(state.zoom - 0.25).toFixed(2));
    renderRadarPanel();
  });
  els.zoomReset.addEventListener("click", () => {
    state.zoom = 1;
    renderRadarPanel();
  });
  els.zoomResetPct.addEventListener("click", () => {
    state.zoom = 1;
    renderRadarPanel();
  });
  els.radarWell.addEventListener("wheel", (ev) => {
    if (isMobile()) return;
    ev.preventDefault();
    state.zoom = Math.max(0.75, Math.min(2.5, +(state.zoom + (ev.deltaY < 0 ? 0.1 : -0.1)).toFixed(2)));
    renderRadarPanel();
  }, { passive: false });

  ["kpiClosest", "kpiLargest", "kpiPeak"].forEach((id) => {
    els[id].addEventListener("click", () => {
      if (els[id].dataset.key) selectObject(els[id].dataset.key, { openSheet: isMobile() });
    });
    els[id].addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" && els[id].dataset.key) selectObject(els[id].dataset.key, { openSheet: isMobile() });
    });
  });

  els.threatBanner.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-inspect]");
    if (btn) selectObject(btn.getAttribute("data-inspect"), { openDrawer: !isMobile(), openSheet: isMobile() });
  });

  els.drawerScrim.addEventListener("click", closeDrawer);
  els.sheetScrim.addEventListener("click", closeSheet);

  let sheetStartY = null;
  els.bottomSheet.addEventListener("touchstart", (ev) => {
    sheetStartY = ev.touches[0].clientY;
  }, { passive: true });
  els.bottomSheet.addEventListener("touchend", (ev) => {
    if (sheetStartY == null) return;
    const dy = ev.changedTouches[0].clientY - sheetStartY;
    if (dy > 70) closeSheet();
    sheetStartY = null;
  });

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      if (state.sheetOpen) closeSheet();
      else if (state.drawerOpen) closeDrawer();
      else {
        state.zoom = 1;
        hideHud();
        renderRadarPanel();
      }
    }
    if (state.sheetOpen || state.drawerOpen) return;
    if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
      ev.preventDefault();
      cycleSelection(ev.key === "ArrowRight" ? 1 : -1);
    }
    if (ev.key === "Enter" && document.activeElement?.classList?.contains("neo-node")) {
      selectObject(document.activeElement.getAttribute("data-key"), { openDrawer: !isMobile(), openSheet: isMobile() });
    }
  });

  window.addEventListener("resize", () => {
    renderRadarPanel();
    renderKpis();
    renderTrends();
    renderHof();
  });
}

function cacheEls() {
  [
    "statusPill", "statusPillText", "datePrev", "dateNext", "dateLabel", "dateCountMobile",
    "syncIndicator", "syncLabel", "threatBanner", "offlineBanner", "offlineDetail", "offlineCache",
    "retrySync", "kpiObjects", "kpiObjectsValue", "kpiObjectsSub", "kpiPha", "kpiPhaValue", "kpiPhaSub",
    "kpiClosest", "kpiClosestValue", "kpiClosestSub", "kpiLargest", "kpiLargestValue", "kpiLargestSub",
    "kpiPeak", "kpiPeakValue", "kpiPeakSub", "radarScaleChip", "insideMoonPill", "radarWell",
    "radarContainer", "radarHud", "radarEpoch", "radarLocked", "radarFooterLeft", "radarFooterLocked", "radarFooterMobile", "zoomOut", "zoomIn",
    "zoomReset", "zoomResetPct", "inspectorBody", "trendsTitle", "trendChart", "trendArchiveNote", "scopeDay", "scopeArchive",
    "scopeDayCount", "scopeArchiveCount", "searchInput", "countAll", "countPha", "countClose", "countSentry",
    "emptyFilter", "emptyTitle", "emptyDetail", "clearFilters", "catalogBody", "mobileCards", "mobileCatalogMeta", "mobileCatalogSort",
    "hofMeta", "hofGrid", "detailDrawer", "drawerScrim", "drawerBody", "bottomSheet", "sheetScrim", "sheetBody",
    "chartTooltip", "liveRegion", "linkCsv", "linkSvg", "footerCsv", "footerSvg", "offlineSvgLink",
  ].forEach((id) => {
    els[id] = $(id);
  });
}

async function init() {
  setBusy(true);
  state.loading = true;
  state.lastError = null;
  els.offlineBanner.hidden = true;
  applyAssetLinks();
  try {
    const data = await loadTelemetry();
    state.objects = data.objects;
    state.dates = data.dates;
    state.csvUrl = data.csvUrl;
    state.syncedAt = data.syncedAt;
    state.selectedDate = data.latestDate;
    const first = dayObjects().slice().sort((a, b) => a.missLd - b.missLd)[0];
    state.selectedKey = first?.key || null;
    applyAssetLinks();
    state.loading = false;
    setBusy(false);
    renderAll();
  } catch (err) {
    state.loading = false;
    state.lastError = err;
    setBusy(false);
    els.offlineBanner.hidden = false;
    els.offlineDetail.textContent = `data/asteroids.csv returned ${err?.message || "a network error"}. The dashboard stays in an explicit crimson failure state until the feed recovers.`;
    els.offlineCache.textContent = state.syncedAt
      ? `Last verified cache: ${state.syncedAt} · ${state.objects.length} records`
      : "Last verified cache: unavailable";
    renderStatus();
    announce("Telemetry sync failed");
  }
}

cacheEls();
bindUi();
init();
