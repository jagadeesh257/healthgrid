import React, { useState } from "react";
import { api } from "../api/client";

const ENDPOINTS = [
  { method: "GET", path: "/api/health", label: "Service Health", run: () => api.getHealth() },
  {
    method: "GET",
    path: "/api/analytics/overview",
    label: "Network Analytics KPIs",
    run: () => api.getOverview(),
  },
  {
    method: "GET",
    path: "/api/hospitals",
    label: "Live Hospital Telemetry",
    run: () => api.getHospitals(),
  },
  {
    method: "GET",
    path: "/api/patients/recent",
    label: "Recent Patient Dispatches",
    run: () => api.getRecentPatients(10),
  },
  { method: "GET", path: "/api/alerts", label: "Emergency Alert Queue", run: () => api.getAlerts() },
  {
    method: "GET",
    path: "/api/storage/hdfs",
    label: "HDFS Partition Logs",
    run: () => api.getHdfsArchives(),
  },
  {
    method: "POST",
    path: "/api/storage/hdfs/flush",
    label: "Flush Snapshot to HDFS",
    run: () => api.flushHdfs(),
  },
  {
    method: "POST",
    path: "/api/patients/triage",
    label: "Run Critical Cardiac Triage",
    run: () =>
      api.triagePatient({
        patient_code: `PT-${Math.floor(5000 + Math.random() * 4000)}`,
        age: 69,
        required_specialty: "cardiac",
        symptoms: ["chest pain", "shortness of breath"],
        heart_rate: 138,
        spo2: 86.4,
        bp_systolic: 88,
        bp_diastolic: 56,
        temperature_c: 37.2,
        triage_level: 1,
        latitude: 37.7749,
        longitude: -122.4194,
      }),
  },
];

export default function ApiExplorer({ onExecuted }) {
  const [selected, setSelected] = useState(ENDPOINTS[1]);
  const [output, setOutput] = useState(null);
  const [latencyMs, setLatencyMs] = useState(null);

  async function execute(ep) {
    setSelected(ep);
    const start = performance.now();
    const res = await ep.run();
    setLatencyMs(Math.round(performance.now() - start));
    setOutput(res);
    onExecuted?.();
  }

  return (
    <div className="api-layout">
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2>Interactive API &amp; HDFS Explorer</h2>
            <p className="muted">
              Open public endpoint runner — test FastAPI routes &amp; HDFS archival directly here
            </p>
          </div>
        </div>
        <div className="endpoint-list">
          {ENDPOINTS.map((ep) => (
            <button
              key={ep.path}
              className={`endpoint-btn ${selected.path === ep.path ? "active" : ""}`}
              onClick={() => execute(ep)}
            >
              <span className={`method-tag ${ep.method.toLowerCase()}`}>{ep.method}</span>
              <div className="endpoint-meta">
                <strong className="mono small">{ep.path}</strong>
                <span className="muted small">{ep.label}</span>
              </div>
              <span className="run-label">Execute →</span>
            </button>
          ))}
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <div>
            <h2>Response Inspector</h2>
            <p className="muted mono small">
              {selected.method} {selected.path}
              {latencyMs !== null ? ` · 200 OK (${latencyMs} ms)` : ""}
            </p>
          </div>
        </div>
        <pre className="json-viewer">
          {output
            ? JSON.stringify(output, null, 2)
            : "Click any endpoint on the left to execute it live and inspect the JSON response."}
        </pre>
      </div>
    </div>
  );
}
