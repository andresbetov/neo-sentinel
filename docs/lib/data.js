/** CSV loading, threat classification, and derived NASA telemetry. */

export const LD_KM = 384400;
export const SPEED_OF_LIGHT_KM_S = 299792.458;
export const CONCORDE_MACH = 2.02;
export const GITHUB_REPO = "https://github.com/andresbetov/neo-sentinel";

const CSV_CANDIDATES = ["./data/asteroids.csv", "../data/asteroids.csv"];
const INDEX_CANDIDATES = ["./data/index.json", "../data/index.json"];
const SVG_CANDIDATES = ["./assets/radar-today.svg", "../assets/radar-today.svg"];

export function resolveAssetPaths() {
  const nested = window.location.pathname.includes("/docs");
  return {
    csv: nested ? "../data/asteroids.csv" : "./data/asteroids.csv",
    svg: nested ? "../assets/radar-today.svg" : "./assets/radar-today.svg",
    index: nested ? "../data/index.json" : "./data/index.json",
  };
}

function parseCsv(text) {
  const rows = [];
  let row = [];
  let cell = "";
  let inQuotes = false;
  const src = String(text ?? "").replace(/^\uFEFF/, "");
  for (let i = 0; i < src.length; i += 1) {
    const ch = src[i];
    if (inQuotes) {
      if (ch === '"') {
        if (src[i + 1] === '"') {
          cell += '"';
          i += 1;
        } else {
          inQuotes = false;
        }
      } else {
        cell += ch;
      }
    } else if (ch === '"') {
      inQuotes = true;
    } else if (ch === ",") {
      row.push(cell);
      cell = "";
    } else if (ch === "\n") {
      row.push(cell);
      rows.push(row);
      row = [];
      cell = "";
    } else if (ch !== "\r") {
      cell += ch;
    }
  }
  if (cell.length || row.length) {
    row.push(cell);
    rows.push(row);
  }
  return rows.filter((r) => r.some((c) => String(c).trim() !== ""));
}

function toBool(value) {
  return String(value ?? "").trim().toLowerCase() === "true";
}

function toNum(value) {
  const n = Number(value);
  return Number.isFinite(n) ? n : 0;
}

export function classifyThreat(obj) {
  if (obj.missLd < 1) return "critical";
  if (obj.missLd < 10 || obj.pha) return "elevated";
  return "nominal";
}

export function classifyDay(objects) {
  if (!objects.length) return "nominal";
  if (objects.some((o) => o.missLd < 1)) return "critical";
  if (objects.some((o) => o.missLd < 10 || o.pha)) return "elevated";
  return "nominal";
}

export function hashAngle(id) {
  let h = 2166136261;
  const s = String(id);
  for (let i = 0; i < s.length; i += 1) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return ((h >>> 0) / 4294967295) * Math.PI * 2;
}

function decorate(raw) {
  const missLd = toNum(raw.miss_distance_ld);
  const missKm = toNum(raw.miss_distance_km);
  const missAu = toNum(raw.miss_distance_au);
  const vKms = toNum(raw.relative_velocity_km_s);
  const vKmh = toNum(raw.relative_velocity_km_h);
  const mach = toNum(raw.relative_velocity_mach) || vKmh / 1235;
  const dMin = toNum(raw.estimated_diameter_min_m);
  const dMax = toNum(raw.estimated_diameter_max_m);
  const dAvg = toNum(raw.estimated_diameter_avg_m) || (dMin + dMax) / 2;
  const obj = {
    id: String(raw.neo_reference_id ?? "").trim(),
    name: String(raw.name ?? "").trim(),
    date: String(raw.approach_date_utc ?? "").trim(),
    datetime: String(raw.close_approach_datetime_utc ?? "").trim(),
    pha: toBool(raw.is_potentially_hazardous),
    sentry: toBool(raw.is_sentry_object),
    h: toNum(raw.absolute_magnitude_h),
    dMin,
    dMax,
    dAvg,
    vKms,
    vKmh,
    mach,
    missKm,
    missAu,
    missLd,
    orbiting: String(raw.orbiting_body ?? "Earth").trim() || "Earth",
    humanDiam: String(raw.human_diameter_scale ?? "").trim(),
    humanVel: String(raw.human_velocity_scale ?? "").trim(),
    humanDist: String(raw.human_distance_scale ?? "").trim(),
    jplUrl: String(raw.nasa_jpl_url ?? "").trim(),
  };
  obj.threat = classifyThreat(obj);
  obj.angle = hashAngle(obj.id || obj.name);
  obj.lightTimeSec = missKm / SPEED_OF_LIGHT_KM_S;
  obj.concorde = mach / CONCORDE_MACH;
  obj.key = `${obj.date}::${obj.id}`;
  return obj;
}

export function parseAsteroidCsv(text) {
  const rows = parseCsv(text);
  if (rows.length < 2) return [];
  const headers = rows[0].map((h) => h.trim());
  return rows.slice(1).map((cols) => {
    const raw = {};
    headers.forEach((h, i) => {
      raw[h] = cols[i] ?? "";
    });
    return decorate(raw);
  }).filter((o) => o.id && o.date);
}

async function fetchFirst(urls, asJson) {
  let lastErr = null;
  for (const url of urls) {
    try {
      const resp = await fetch(url, { cache: "no-store" });
      if (!resp.ok) {
        lastErr = new Error(`HTTP ${resp.status} for ${url}`);
        continue;
      }
      const payload = asJson ? await resp.json() : await resp.text();
      return { url, payload };
    } catch (err) {
      lastErr = err;
    }
  }
  throw lastErr || new Error("Telemetry fetch failed");
}

export async function loadTelemetry() {
  const csv = await fetchFirst(CSV_CANDIDATES, false);
  const objects = parseAsteroidCsv(csv.payload);
  let index = null;
  try {
    index = (await fetchFirst(INDEX_CANDIDATES, true)).payload;
  } catch {
    index = null;
  }
  const dates = [...new Set(objects.map((o) => o.date))].sort();
  return {
    objects,
    dates,
    latestDate: dates[dates.length - 1] || null,
    csvUrl: csv.url,
    index,
    syncedAt: index?.updated_at_utc || objects[objects.length - 1]?.datetime || null,
  };
}

export function svgFallbackUrl() {
  return resolveAssetPaths().svg;
}

export { SVG_CANDIDATES };

export function objectsForDate(objects, date) {
  return objects.filter((o) => o.date === date);
}

export function uniqueDates(objects) {
  return [...new Set(objects.map((o) => o.date))].sort();
}

export function daySummary(objects) {
  if (!objects.length) {
    return {
      total: 0,
      pha: 0,
      sentry: 0,
      elevated: 0,
      threat: "nominal",
      closest: null,
      largest: null,
      fastest: null,
    };
  }
  const closest = objects.reduce((a, b) => (a.missLd <= b.missLd ? a : b));
  const largest = objects.reduce((a, b) => (a.dMax >= b.dMax ? a : b));
  const fastest = objects.reduce((a, b) => (a.vKms >= b.vKms ? a : b));
  return {
    total: objects.length,
    pha: objects.filter((o) => o.pha).length,
    sentry: objects.filter((o) => o.sentry).length,
    elevated: objects.filter((o) => o.threat === "elevated" || o.threat === "critical").length,
    threat: classifyDay(objects),
    closest,
    largest,
    fastest,
  };
}

export function hallOfFame(objects) {
  if (!objects.length) {
    return { closest: null, closestPha: null, largest: null, fastest: null, sentry: null };
  }
  const closest = objects.reduce((a, b) => (a.missLd <= b.missLd ? a : b));
  const pha = objects.filter((o) => o.pha);
  const closestPha = pha.length ? pha.reduce((a, b) => (a.missLd <= b.missLd ? a : b)) : null;
  const largest = objects.reduce((a, b) => (a.dMax >= b.dMax ? a : b));
  const fastest = objects.reduce((a, b) => (a.vKms >= b.vKms ? a : b));
  const sentryObjs = objects.filter((o) => o.sentry);
  const sentry = sentryObjs.length
    ? sentryObjs.reduce((a, b) => (a.missLd <= b.missLd ? a : b))
    : null;
  return { closest, closestPha, largest, fastest, sentry };
}

export function dailySeries(objects) {
  const map = new Map();
  for (const obj of objects) {
    if (!map.has(obj.date)) {
      map.set(obj.date, { date: obj.date, total: 0, pha: 0, minLd: Infinity, closest: null });
    }
    const day = map.get(obj.date);
    day.total += 1;
    if (obj.pha) day.pha += 1;
    if (obj.missLd < day.minLd) {
      day.minLd = obj.missLd;
      day.closest = obj;
    }
  }
  return [...map.values()].sort((a, b) => a.date.localeCompare(b.date));
}

export function formatTimeUtc(datetime) {
  const m = String(datetime).match(/T(\d{2}:\d{2})/);
  return m ? `${m[1]} UTC` : "—";
}

export function formatDateShort(date) {
  const d = new Date(`${date}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return date;
  return d.toLocaleString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}

export function fmt(val, decimals = 2) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  return Number(val).toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function fmtInt(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  return Math.round(Number(val)).toLocaleString("en-US");
}

export function formatDistance(obj, unit) {
  if (!obj) return "—";
  if (unit === "km") return `${fmtInt(obj.missKm)} km`;
  if (unit === "au") return `${fmt(obj.missAu, 6)} AU`;
  return `${fmt(obj.missLd, 4)} LD`;
}

export function formatDistanceValue(obj, unit) {
  if (!obj) return "—";
  if (unit === "km") return fmtInt(obj.missKm);
  if (unit === "au") return fmt(obj.missAu, 6);
  return fmt(obj.missLd, 4);
}

export function distanceUnitLabel(unit) {
  if (unit === "km") return "km";
  if (unit === "au") return "AU";
  return "LD";
}

export function safeHttpUrl(url) {
  if (typeof url !== "string") return "";
  const trimmed = url.trim();
  if (!trimmed) return "";
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === "https:" || parsed.protocol === "http:") return parsed.href;
    return "";
  } catch {
    return "";
  }
}

export function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function threatSymbol(threat) {
  if (threat === "critical") return "▲";
  if (threat === "elevated") return "◆";
  return "●";
}

export function threatLabel(threat) {
  return String(threat || "nominal").toUpperCase();
}

export function proximityFill(missLd) {
  const max = 200;
  const frac = Math.max(0.06, Math.min(1, 1 - Math.log10(missLd + 1) / Math.log10(max + 1)));
  return `${(frac * 100).toFixed(1)}%`;
}

export function sentryUrl(obj) {
  const des = encodeURIComponent(obj.name.replace(/[()]/g, "").trim());
  return `https://cneos.jpl.nasa.gov/sentry/details.html#?des=${des}`;
}
