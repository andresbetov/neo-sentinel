(() => {
  "use strict";

  const state = {
    dataBase: "./data",
    manifest: null,
    records: null,
    snapshot: null,
    selectedId: null,
    phaOnly: false,
    searchQuery: "",
    sortBy: "distance_asc",
  };

  const els = {
    threatBadge: document.getElementById("threatBadge"),
    dateSelect: document.getElementById("dateSelect"),
    kpiTotal: document.getElementById("kpiTotal"),
    kpiDateSub: document.getElementById("kpiDateSub"),
    kpiPha: document.getElementById("kpiPha"),
    kpiSentrySub: document.getElementById("kpiSentrySub"),
    kpiClosest: document.getElementById("kpiClosest"),
    kpiClosestSub: document.getElementById("kpiClosestSub"),
    kpiLargest: document.getElementById("kpiLargest"),
    kpiFastestSub: document.getElementById("kpiFastestSub"),
    radarContainer: document.getElementById("radarContainer"),
    inspectorBody: document.getElementById("inspectorBody"),
    trendChart: document.getElementById("trendChart"),
    trendDaysLabel: document.getElementById("trendDaysLabel"),
    recordsMeta: document.getElementById("recordsMeta"),
    recordsGrid: document.getElementById("recordsGrid"),
    searchInput: document.getElementById("searchInput"),
    filterAll: document.getElementById("filterAll"),
    filterPha: document.getElementById("filterPha"),
    sortSelect: document.getElementById("sortSelect"),
    catalogBody: document.getElementById("catalogBody"),
    generatedAt: document.getElementById("generatedAt"),
  };

  function escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function safeHttpUrl(url) {
    if (typeof url !== "string") return "";
    const trimmed = url.trim();
    if (!trimmed) return "";
    try {
      const parsed = new URL(trimmed);
      if (parsed.protocol === "https:" || parsed.protocol === "http:") {
        return parsed.href;
      }
      return "";
    } catch {
      return "";
    }
  }

  function fmtNum(val, decimals = 2) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return Number(val).toLocaleString("en-US", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
  }

  async function fetchJsonWithFallback(relPath) {
    const candidates = [`${state.dataBase}/${relPath}`, `../data/${relPath}`];
    let lastErr = null;
    for (const url of candidates) {
      try {
        const resp = await fetch(url, { cache: "no-store" });
        if (resp.ok) {
          if (url.startsWith("../data/")) state.dataBase = "../data";
          return await resp.json();
        }
        lastErr = new Error(`HTTP ${resp.status} for ${url}`);
      } catch (err) {
        lastErr = err;
      }
    }
    throw lastErr || new Error(`Failed to load ${relPath}`);
  }

  function hashAngle(id) {
    let h = 2166136261;
    const s = String(id);
    for (let i = 0; i < s.length; i += 1) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return ((h >>> 0) / 4294967295) * Math.PI * 2;
  }

  function ldToRadius(ld, rMin, rMax) {
    const clamped = Math.max(0, Math.min(Number(ld) || 0, 100));
    const frac = Math.log10(1 + clamped) / Math.log10(101);
    return rMin + (rMax - rMin) * frac;
  }

  function renderRadar() {
    const snap = state.snapshot;
    if (!snap) return;

    const size = 520;
    const cx = size / 2;
    const cy = size / 2;
    const rMin = 24;
    const rMax = 228;
    const rings = [
      { ld: 1, label: "1 LD · MOON", moon: true },
      { ld: 5, label: "5 LD", moon: false },
      { ld: 15, label: "15 LD", moon: false },
      { ld: 50, label: "50 LD", moon: false },
      { ld: 100, label: "100+ LD", moon: false },
    ];

    const ringMarkup = rings
      .map((ring) => {
        const r = ldToRadius(ring.ld, rMin, rMax);
        const stroke = ring.moon ? "#38bdf8" : "#1e3a5f";
        const dash = ring.moon ? 'stroke-dasharray="5 4"' : "";
        return `
          <circle cx="${cx}" cy="${cy}" r="${r.toFixed(1)}" fill="none"
            stroke="${stroke}" stroke-opacity="0.65" stroke-width="${ring.moon ? 1.4 : 1}" ${dash} />
          <text x="${cx + 5}" y="${(cy - r - 4).toFixed(1)}" fill="${ring.moon ? "#7dd3fc" : "#64748b"}"
            font-family="ui-monospace, monospace" font-size="9.5">${ring.label}</text>
        `;
      })
      .join("");

    const objects = snap.objects || [];
    const nodesMarkup = objects
      .map((obj) => {
        const r = ldToRadius(obj.miss_distance_ld, rMin, rMax);
        const angle = hashAngle(obj.neo_reference_id);
        const x = cx + r * Math.cos(angle);
        const y = cy + r * Math.sin(angle);
        const clampedDiam = Math.max(1, Math.min(obj.estimated_diameter_max_m || 10, 5000));
        const dotR = 4 + (Math.log10(clampedDiam) / Math.log10(5000)) * 7.5;
        const isSelected = obj.neo_reference_id === state.selectedId;
        const isSub = Number(obj.miss_distance_ld) < 1.0;

        let fill = "#38bdf8";
        let stroke = "#e0f2fe";
        if (obj.is_potentially_hazardous) {
          fill = "#f43f5e";
          stroke = "#fecdd3";
        } else if (isSub) {
          fill = "#f59e0b";
          stroke = "#fef3c7";
        }

        const halo = obj.is_potentially_hazardous
          ? `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(dotR + 5).toFixed(1)}"
               fill="none" stroke="#fb7185" stroke-width="1.2" stroke-dasharray="2.5 2" />`
          : "";

        const selRing = isSelected
          ? `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(dotR + 9).toFixed(1)}"
               fill="none" stroke="#f8fafc" stroke-width="1.8" />`
          : "";

        return `
          <g class="neo-node" data-neo-id="${escapeHtml(obj.neo_reference_id)}" role="button" tabindex="0"
             aria-label="${escapeHtml(obj.name)} at ${fmtNum(obj.miss_distance_ld, 2)} lunar distances">
            <title>${escapeHtml(obj.name)} · ${fmtNum(obj.miss_distance_ld, 2)} LD · ${fmtNum(obj.estimated_diameter_max_m, 1)} m</title>
            ${halo}
            ${selRing}
            <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${dotR.toFixed(1)}"
              fill="${fill}" stroke="${stroke}" stroke-width="1.2" />
          </g>
        `;
      })
      .join("");

    const emptyNote =
      objects.length === 0
        ? `<text x="${cx}" y="${cy + 68}" fill="#64748b" font-family="ui-monospace, monospace" font-size="11" text-anchor="middle">NO CLOSE APPROACHES REPORTED</text>`
        : "";

    els.radarContainer.innerHTML = `
      <svg viewBox="0 0 ${size} ${size}" role="img" aria-label="Interactive orbital proximity radar">
        <defs>
          <radialGradient id="earthCore" cx="35%" cy="35%" r="70%">
            <stop offset="0%" stop-color="#7dd3fc" />
            <stop offset="55%" stop-color="#0284c7" />
            <stop offset="100%" stop-color="#082f49" />
          </radialGradient>
        </defs>
        <line x1="${cx - rMax - 8}" y1="${cy}" x2="${cx + rMax + 8}" y2="${cy}" stroke="#1e293b" stroke-dasharray="3 5" />
        <line x1="${cx}" y1="${cy - rMax - 8}" x2="${cx}" y2="${cy + rMax + 8}" stroke="#1e293b" stroke-dasharray="3 5" />
        ${ringMarkup}
        <circle cx="${cx}" cy="${cy}" r="11" fill="url(#earthCore)" stroke="#bae6fd" stroke-width="1.1" />
        <text x="${cx}" y="${cy + 23}" fill="#bae6fd" font-family="ui-monospace, monospace" font-size="9" font-weight="700" text-anchor="middle">EARTH</text>
        ${nodesMarkup}
        ${emptyNote}
      </svg>
    `;

    els.radarContainer.querySelectorAll(".neo-node").forEach((node) => {
      const select = () => selectObject(node.getAttribute("data-neo-id"));
      node.addEventListener("click", select);
      node.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          select();
        }
      });
    });
  }

  function renderInspector() {
    const snap = state.snapshot;
    if (!snap || !snap.objects || snap.objects.length === 0) {
      els.inspectorBody.innerHTML = '<p class="muted">No close approaches recorded for this UTC date.</p>';
      return;
    }
    const obj = snap.objects.find((o) => o.neo_reference_id === state.selectedId) || snap.objects[0];
    state.selectedId = obj.neo_reference_id;

    const flags = [
      obj.is_potentially_hazardous ? '<span class="tag tag-pha">PHA</span>' : '<span class="tag tag-neo">NEO</span>',
      obj.is_sentry_object ? '<span class="tag tag-sentry">SENTRY</span>' : "",
    ].join("");

    const safeUrl = safeHttpUrl(obj.nasa_jpl_url);
    const jplLinkMarkup = safeUrl
      ? `<a class="jpl-btn" href="${escapeHtml(safeUrl)}" target="_blank" rel="noopener noreferrer">Open Official NASA JPL Small-Body Entry ↗</a>`
      : '<p class="muted mono" style="font-size:0.78rem;">Official JPL URL unavailable for this entry.</p>';

    els.inspectorBody.innerHTML = `
      <div class="inspector-title">
        <h3>${escapeHtml(obj.name)}</h3>
        <div>${flags}</div>
      </div>
      <div class="muted mono" style="font-size:0.75rem;">
        NASA ID: ${escapeHtml(obj.neo_reference_id)} · Orbiting: ${escapeHtml(obj.orbiting_body)} · UTC: ${escapeHtml(obj.close_approach_datetime_utc)}
      </div>

      <div class="spec-grid">
        <div class="spec-item">
          <span>Miss Distance</span>
          <strong class="accent-cyan">${fmtNum(obj.miss_distance_ld, 4)} LD</strong>
          <small>${fmtNum(obj.miss_distance_km, 0)} km · ${fmtNum(obj.miss_distance_au, 6)} AU</small>
        </div>
        <div class="spec-item">
          <span>Estimated Diameter</span>
          <strong>${fmtNum(obj.estimated_diameter_min_m, 1)} – ${fmtNum(obj.estimated_diameter_max_m, 1)} m</strong>
          <small>Average: ${fmtNum(obj.estimated_diameter_avg_m, 1)} m</small>
        </div>
        <div class="spec-item">
          <span>Relative Velocity</span>
          <strong>${fmtNum(obj.relative_velocity_km_s, 3)} km/s</strong>
          <small>${fmtNum(obj.relative_velocity_km_h, 0)} km/h · Mach ${fmtNum(obj.relative_velocity_mach, 1)}</small>
        </div>
        <div class="spec-item">
          <span>Absolute Magnitude (H)</span>
          <strong>${fmtNum(obj.absolute_magnitude_h, 2)}</strong>
          <small>Lower H = intrinsically brighter/larger</small>
        </div>
      </div>

      <div class="human-box">
        <strong>Human-Scale Context:</strong><br />
        • Size: ${escapeHtml(obj.human_scale?.diameter_comparison)}<br />
        • Speed: ${escapeHtml(obj.human_scale?.velocity_comparison)}<br />
        • Proximity: ${escapeHtml(obj.human_scale?.distance_comparison)}
      </div>

      ${jplLinkMarkup}
    `;
  }

  function renderTable() {
    const snap = state.snapshot;
    if (!snap) return;

    let items = [...(snap.objects || [])];
    if (state.phaOnly) {
      items = items.filter((o) => o.is_potentially_hazardous);
    }
    if (state.searchQuery) {
      const q = state.searchQuery.toLowerCase();
      items = items.filter(
        (o) =>
          String(o.name ?? "").toLowerCase().includes(q) ||
          String(o.neo_reference_id ?? "").toLowerCase().includes(q)
      );
    }

    items.sort((a, b) => {
      switch (state.sortBy) {
        case "diameter_desc":
          return b.estimated_diameter_max_m - a.estimated_diameter_max_m;
        case "velocity_desc":
          return b.relative_velocity_km_s - a.relative_velocity_km_s;
        case "name_asc":
          return String(a.name ?? "").localeCompare(String(b.name ?? ""));
        case "distance_asc":
        default:
          return a.miss_distance_ld - b.miss_distance_ld;
      }
    });

    if (items.length === 0) {
      const emptyMsg =
        (snap.objects || []).length === 0
          ? "No close approaches reported for this UTC date."
          : "No matching objects for current filters.";
      els.catalogBody.innerHTML = `<tr><td colspan="8" class="muted">${emptyMsg}</td></tr>`;
      return;
    }

    els.catalogBody.innerHTML = items
      .map((o) => {
        const selectedClass = o.neo_reference_id === state.selectedId ? "selected" : "";
        const flags = [
          o.is_potentially_hazardous ? '<span class="tag tag-pha">PHA</span>' : '<span class="tag tag-neo">NEO</span>',
          o.is_sentry_object ? '<span class="tag tag-sentry">SENTRY</span>' : "",
        ].join("");
        const safeUrl = safeHttpUrl(o.nasa_jpl_url);
        const nameMarkup = safeUrl
          ? `<a href="${escapeHtml(safeUrl)}" target="_blank" rel="noopener noreferrer" class="mono"><strong>${escapeHtml(o.name)}</strong></a>`
          : `<span class="mono"><strong>${escapeHtml(o.name)}</strong></span>`;

        return `
          <tr class="${selectedClass}" data-neo-id="${escapeHtml(o.neo_reference_id)}">
            <td>
              ${nameMarkup}
              <div class="muted mono" style="font-size:0.72rem;">ID ${escapeHtml(o.neo_reference_id)}</div>
            </td>
            <td>${flags}</td>
            <td class="mono">
              <strong class="accent-cyan">${fmtNum(o.miss_distance_ld, 2)} LD</strong>
              <div class="muted" style="font-size:0.74rem;">${fmtNum(o.miss_distance_km, 0)} km · ${fmtNum(o.miss_distance_au, 5)} AU</div>
            </td>
            <td class="mono">
              ${fmtNum(o.estimated_diameter_min_m, 1)}–${fmtNum(o.estimated_diameter_max_m, 1)} m
              <div class="muted" style="font-size:0.74rem;">avg ${fmtNum(o.estimated_diameter_avg_m, 1)} m</div>
            </td>
            <td class="mono">
              ${fmtNum(o.relative_velocity_km_s, 2)} km/s
              <div class="muted" style="font-size:0.74rem;">${fmtNum(o.relative_velocity_km_h, 0)} km/h · Mach ${fmtNum(o.relative_velocity_mach, 1)}</div>
            </td>
            <td class="mono">${fmtNum(o.absolute_magnitude_h, 2)}</td>
            <td class="mono" style="white-space:nowrap;">${escapeHtml(o.close_approach_datetime_utc)}</td>
            <td>${escapeHtml(o.human_scale?.diameter_comparison)}; ${escapeHtml(o.human_scale?.distance_comparison)}</td>
          </tr>
        `;
      })
      .join("");

    els.catalogBody.querySelectorAll("tr[data-neo-id]").forEach((row) => {
      row.addEventListener("click", (ev) => {
        if (ev.target && ev.target.closest("a")) return;
        selectObject(row.getAttribute("data-neo-id"));
      });
    });
  }

  function renderSummary() {
    const snap = state.snapshot;
    if (!snap) return;
    const s = snap.summary;
    const rawLevel = String(s.threat_level || "NOMINAL").toLowerCase();
    const level = ["nominal", "elevated", "critical"].includes(rawLevel) ? rawLevel : "nominal";

    els.threatBadge.className = `threat-badge ${level}`;
    els.threatBadge.textContent = `STATUS: ${String(s.threat_level || "NOMINAL")}`;

    els.kpiTotal.textContent = String(s.total_count);
    els.kpiDateSub.textContent = `Date: ${snap.date_utc} UTC`;

    els.kpiPha.textContent = String(s.pha_count);
    els.kpiPha.className = `kpi-value ${s.pha_count > 0 ? "accent-crimson" : "accent-emerald"}`;
    els.kpiSentrySub.textContent = `Sentry monitored: ${s.sentry_count}`;

    els.kpiClosest.textContent = s.closest_approach_ld !== null ? `${fmtNum(s.closest_approach_ld, 2)} LD` : "—";
    els.kpiClosestSub.textContent = s.closest_object_name
      ? `${s.closest_object_name} (${fmtNum(s.closest_approach_km, 0)} km)`
      : "No close approaches";

    els.kpiLargest.textContent = s.largest_diameter_max_m !== null ? `${fmtNum(s.largest_diameter_max_m, 1)} m` : "—";
    els.kpiFastestSub.textContent = s.fastest_velocity_km_s !== null
      ? `Peak velocity: ${fmtNum(s.fastest_velocity_km_s, 2)} km/s`
      : "Peak velocity: —";

    els.generatedAt.textContent = `Snapshot generated: ${snap.generated_at_utc}`;
  }

  function renderTrendChart() {
    const days = (state.manifest?.days || []).slice(0, 30).reverse();
    els.trendDaysLabel.textContent = `${days.length} day${days.length === 1 ? "" : "s"}`;
    if (days.length === 0) {
      els.trendChart.innerHTML = '<p class="muted">No historical data yet.</p>';
      return;
    }

    const w = 540;
    const h = 195;
    const padL = 32;
    const padR = 12;
    const padT = 16;
    const padB = 34;
    const chartW = w - padL - padR;
    const chartH = h - padT - padB;
    const maxVal = Math.max(5, ...days.map((d) => Number(d.total_count) || 0));
    const slotW = chartW / Math.max(days.length, 1);
    const barW = Math.max(6, Math.min(28, slotW * 0.65));

    const bars = days
      .map((d, idx) => {
        const totalCount = Math.max(0, Number(d.total_count) || 0);
        const phaCount = Math.max(0, Number(d.pha_count) || 0);
        const x = padL + idx * slotW + (slotW - barW) / 2;
        const totalH = (totalCount / maxVal) * chartH;
        const phaH = (phaCount / maxVal) * chartH;
        const yTotal = padT + chartH - totalH;
        const yPha = padT + chartH - phaH;
        const showLabel = days.length <= 10 || idx === 0 || idx === days.length - 1 || idx % 5 === 0;
        const dateStr = String(d.date ?? "");
        const dateShort = escapeHtml(dateStr.slice(5));
        return `
          <g>
            <title>${escapeHtml(dateStr)}: ${totalCount} NEOs (${phaCount} PHA)</title>
            <rect x="${x.toFixed(1)}" y="${yTotal.toFixed(1)}" width="${barW.toFixed(1)}" height="${totalH.toFixed(1)}" rx="3" fill="#38bdf8" fill-opacity="0.72" />
            ${phaCount > 0 ? `<rect x="${x.toFixed(1)}" y="${yPha.toFixed(1)}" width="${barW.toFixed(1)}" height="${phaH.toFixed(1)}" rx="3" fill="#f43f5e" />` : ""}
            ${showLabel ? `<text x="${(x + barW / 2).toFixed(1)}" y="${h - 10}" text-anchor="middle" fill="#64748b" font-family="ui-monospace, monospace" font-size="9">${dateShort}</text>` : ""}
          </g>
        `;
      })
      .join("");

    els.trendChart.innerHTML = `
      <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="30-day NEO activity bar chart">
        <line x1="${padL}" y1="${padT + chartH}" x2="${w - padR}" y2="${padT + chartH}" stroke="#334155" />
        <text x="${padL - 6}" y="${padT + 8}" text-anchor="end" fill="#64748b" font-family="ui-monospace, monospace" font-size="9">${maxVal}</text>
        <text x="${padL - 6}" y="${padT + chartH}" text-anchor="end" fill="#64748b" font-family="ui-monospace, monospace" font-size="9">0</text>
        ${bars}
      </svg>
    `;
  }

  function renderRecords() {
    const rec = state.records;
    if (!rec) return;
    els.recordsMeta.textContent = `${rec.total_days_tracked} day(s) · ${rec.total_observations} observations · ${rec.total_unique_objects} unique NEOs`;

    const cards = [
      { label: "Closest Approach", entry: rec.closest_approach },
      { label: "Closest PHA", entry: rec.closest_pha },
      { label: "Largest Diameter", entry: rec.largest_diameter },
      { label: "Fastest Velocity", entry: rec.fastest_velocity },
    ];

    els.recordsGrid.innerHTML = cards
      .map(({ label, entry }) => {
        if (!entry) {
          return `
            <div class="record-card">
              <span class="label">${escapeHtml(label)}</span>
              <span class="val">—</span>
              <span class="meta">No qualifying record yet</span>
            </div>
          `;
        }
        const valStr =
          entry.unit === "LD"
            ? `${fmtNum(entry.value, 3)} LD`
            : entry.unit === "m"
            ? `${fmtNum(entry.value, 1)} m`
            : `${fmtNum(entry.value, 2)} ${escapeHtml(entry.unit)}`;
        const safeUrl = safeHttpUrl(entry.nasa_jpl_url);
        const objMarkup = safeUrl
          ? `<a class="obj mono" href="${escapeHtml(safeUrl)}" target="_blank" rel="noopener noreferrer">${escapeHtml(entry.name)}</a>`
          : `<span class="obj mono">${escapeHtml(entry.name)}</span>`;

        return `
          <div class="record-card">
            <span class="label">${escapeHtml(label)}</span>
            <span class="val">${valStr}</span>
            ${objMarkup}
            <span class="meta">${escapeHtml(entry.human_scale_note)} · ${escapeHtml(entry.approach_date_utc)}</span>
          </div>
        `;
      })
      .join("");
  }

  function selectObject(neoId) {
    state.selectedId = neoId;
    renderRadar();
    renderInspector();
    renderTable();
  }

  async function loadDate(dateStr) {
    const entry = (state.manifest?.days || []).find((d) => d.date === dateStr);
    const relPath = entry
      ? entry.path.replace(/^data\//, "")
      : `daily/${dateStr.slice(0, 4)}/${dateStr}.json`;
    state.snapshot = await fetchJsonWithFallback(relPath);
    state.selectedId = state.snapshot.objects?.[0]?.neo_reference_id || null;
    renderSummary();
    renderRadar();
    renderInspector();
    renderTable();
  }

  async function init() {
    try {
      const [manifest, records] = await Promise.all([
        fetchJsonWithFallback("index.json"),
        fetchJsonWithFallback("records.json"),
      ]);
      state.manifest = manifest;
      state.records = records;

      const days = manifest.days || [];
      if (days.length === 0) {
        els.dateSelect.innerHTML = '<option value="">No scans yet</option>';
        els.threatBadge.textContent = "STATUS: NOMINAL";
        els.radarContainer.innerHTML = '<p class="muted">No orbital scans archived yet.</p>';
        els.catalogBody.innerHTML = '<tr><td colspan="8" class="muted">No observations recorded yet.</td></tr>';
      } else {
        els.dateSelect.innerHTML = days
          .map((d) => `<option value="${escapeHtml(d.date)}">${escapeHtml(d.date)} (${Number(d.total_count) || 0})</option>`)
          .join("");
      }

      renderTrendChart();
      renderRecords();

      if (manifest.latest_date) {
        els.dateSelect.value = manifest.latest_date;
        await loadDate(manifest.latest_date);
      }
    } catch (err) {
      els.radarContainer.innerHTML = `<p class="muted">Unable to load telemetry data: ${escapeHtml(err.message)}</p>`;
      els.threatBadge.textContent = "STATUS: OFFLINE";
    }
  }

  els.dateSelect.addEventListener("change", async (ev) => {
    const target = ev.target.value;
    if (!target) return;
    try {
      await loadDate(target);
    } catch (err) {
      els.radarContainer.innerHTML = `<p class="muted">Unable to load snapshot for ${escapeHtml(target)}: ${escapeHtml(err.message)}</p>`;
    }
  });
  els.searchInput.addEventListener("input", (ev) => {
    state.searchQuery = ev.target.value.trim();
    renderTable();
  });
  els.sortSelect.addEventListener("change", (ev) => {
    state.sortBy = ev.target.value;
    renderTable();
  });
  els.filterAll.addEventListener("click", () => {
    state.phaOnly = false;
    els.filterAll.classList.add("active");
    els.filterPha.classList.remove("active");
    renderTable();
  });
  els.filterPha.addEventListener("click", () => {
    state.phaOnly = true;
    els.filterPha.classList.add("active");
    els.filterAll.classList.remove("active");
    renderTable();
  });

  init();
})();
