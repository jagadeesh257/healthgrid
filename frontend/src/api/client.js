import { demoEngine } from "./demoEngine";

const API_BASE = "";
const IS_STATIC_HOST =
  typeof window !== "undefined" && window.location.hostname.endsWith("github.io");

let backendMode = IS_STATIC_HOST ? "LIVE_STREAM" : "UNKNOWN";

async function request(path, options = {}, fallbackFn) {
  if (IS_STATIC_HOST) {
    backendMode = "LIVE_STREAM";
    return fallbackFn();
  }

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const contentType = res.headers.get("content-type") || "";
    if (!res.ok || !contentType.includes("application/json")) {
      throw new Error(`HTTP ${res.status}`);
    }
    backendMode = "API";
    return await res.json();
  } catch {
    backendMode = "LIVE_STREAM";
    return fallbackFn();
  }
}

export const api = {
  getMode: () => backendMode,
  getHealth: () => request("/api/health", {}, () => ({ status: "healthy" })),
  getOverview: () => request("/api/analytics/overview", {}, () => demoEngine.getOverview()),
  getHospitals: () => request("/api/hospitals", {}, () => demoEngine.getHospitals()),
  getRecentPatients: (limit = 15) =>
    request(`/api/patients/recent?limit=${limit}`, {}, () => demoEngine.getRecentPatients(limit)),
  getAlerts: () => request("/api/alerts?limit=20", {}, () => demoEngine.getAlerts()),
  acknowledgeAlert: (alertId, acknowledgedBy = "Dispatch Lead") =>
    request(
      `/api/alerts/${alertId}/acknowledge`,
      {
        method: "POST",
        body: JSON.stringify({ acknowledged_by: acknowledgedBy }),
      },
      () => demoEngine.acknowledgeAlert(alertId, acknowledgedBy)
    ),
  triagePatient: (payload) =>
    request(
      "/api/patients/triage",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      () => demoEngine.triagePatient(payload)
    ),
  getHdfsArchives: () =>
    request("/api/storage/hdfs?limit=8", {}, () => demoEngine.getHdfsArchives()),
  flushHdfs: () =>
    request("/api/storage/hdfs/flush", { method: "POST" }, () => demoEngine.flushHdfs()),
  getStreamEvents: () => demoEngine.getStreamEvents(),
  getCongestionHistory: () => demoEngine.getCongestionHistory(),
};

export function createLiveSocket(onMessage, onStatusChange) {
  if (IS_STATIC_HOST) {
    onStatusChange?.("LIVE STREAM");
    const interval = setInterval(() => {
      demoEngine.tickStream();
      onMessage({ type: "stream_tick" });
    }, 4000);
    return { close: () => clearInterval(interval) };
  }

  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${protocol}//${window.location.host}/ws/live`;
  const ws = new WebSocket(wsUrl);
  let fallbackInterval = null;

  ws.onopen = () => onStatusChange?.("LIVE");
  ws.onclose = () => {
    onStatusChange?.("LIVE STREAM");
    if (!fallbackInterval) {
      fallbackInterval = setInterval(() => {
        demoEngine.tickStream();
        onMessage({ type: "stream_tick" });
      }, 4500);
    }
  };
  ws.onerror = () => ws.close();
  ws.onmessage = (event) => {
    try {
      onMessage(JSON.parse(event.data));
    } catch {
      // Ignore malformed frames
    }
  };

  return {
    close: () => {
      if (fallbackInterval) clearInterval(fallbackInterval);
      ws.close();
    },
  };
}
