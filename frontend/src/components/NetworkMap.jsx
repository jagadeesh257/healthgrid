import React, { useState } from "react";

const STATUS_FILL = {
  NORMAL: "#10b981",
  ELEVATED: "#38bdf8",
  CONGESTED: "#f59e0b",
  DIVERT: "#ef4444",
};

function projectCoords(lat, lon) {
  const minLat = 37.725;
  const maxLat = 37.81;
  const minLon = -122.468;
  const maxLon = -122.382;
  const x = ((lon - minLon) / (maxLon - minLon)) * 520 + 40;
  const y = (1 - (lat - minLat) / (maxLat - minLat)) * 220 + 30;
  return {
    x: Math.max(36, Math.min(564, x)),
    y: Math.max(28, Math.min(252, y)),
  };
}

export default function NetworkMap({ hospitals, patients }) {
  const [selectedId, setSelectedId] = useState(null);
  const selected = hospitals.find((h) => h.id === selectedId) || hospitals[0];

  const recentDispatches = patients.slice(0, 4).map((p) => {
    const hosp = hospitals.find((h) => h.id === p.recommended_hospital_id);
    if (!hosp) return null;
    const from = projectCoords(p.latitude || 37.77, p.longitude || -122.42);
    const to = projectCoords(hosp.latitude, hosp.longitude);
    return { id: p.id, code: p.patient_code, tier: p.urgency_tier, from, to, hospId: hosp.id };
  }).filter(Boolean);

  return (
    <div className="panel map-panel">
      <div className="panel-header">
        <div>
          <h2>Live Regional Dispatch &amp; Congestion Topology</h2>
          <p className="muted">Animated ambulance routing &amp; node load status (click node to inspect)</p>
        </div>
        <div className="legend-row">
          <span className="legend-dot normal">Normal</span>
          <span className="legend-dot elevated">Elevated</span>
          <span className="legend-dot congested">Congested</span>
          <span className="legend-dot divert">Divert</span>
        </div>
      </div>

      <div className="map-layout">
        <svg viewBox="0 0 600 280" className="network-svg" role="img" aria-label="Hospital Network Topology">
          <defs>
            <pattern id="grid-bg" width="30" height="30" patternUnits="userSpaceOnUse">
              <path d="M 30 0 L 0 0 0 30" fill="none" stroke="rgba(56, 189, 248, 0.08)" strokeWidth="1" />
            </pattern>
            <radialGradient id="nodeGlow">
              <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.35" />
              <stop offset="100%" stopColor="#38bdf8" stopOpacity="0" />
            </radialGradient>
          </defs>

          <rect width="600" height="280" rx="12" fill="#091021" />
          <rect width="600" height="280" rx="12" fill="url(#grid-bg)" />

          {/* Inter-hospital mesh lines */}
          {hospitals.map((h, i) => {
            const next = hospitals[(i + 1) % hospitals.length];
            if (!next) return null;
            const p1 = projectCoords(h.latitude, h.longitude);
            const p2 = projectCoords(next.latitude, next.longitude);
            return (
              <line
                key={`${h.id}-${next.id}`}
                x1={p1.x}
                y1={p1.y}
                x2={p2.x}
                y2={p2.y}
                stroke="rgba(148, 163, 184, 0.14)"
                strokeWidth="1"
                strokeDasharray="3 4"
              />
            );
          })}

          {/* Animated active patient dispatch arcs */}
          {recentDispatches.map((d) => {
            const midX = (d.from.x + d.to.x) / 2;
            const midY = Math.min(d.from.y, d.to.y) - 24;
            const strokeColor = d.tier === "CRITICAL" ? "#ef4444" : "#38bdf8";
            return (
              <g key={d.id}>
                <path
                  d={`M ${d.from.x} ${d.from.y} Q ${midX} ${midY} ${d.to.x} ${d.to.y}`}
                  fill="none"
                  stroke={strokeColor}
                  strokeWidth="2"
                  strokeOpacity="0.8"
                  className="dispatch-arc"
                />
                <circle cx={d.from.x} cy={d.from.y} r="3.5" fill={strokeColor} />
              </g>
            );
          })}

          {/* Hospital nodes */}
          {hospitals.map((h) => {
            const pos = projectCoords(h.latitude, h.longitude);
            const color = STATUS_FILL[h.status] || "#10b981";
            const isSelected = selected?.id === h.id;
            return (
              <g
                key={h.id}
                transform={`translate(${pos.x}, ${pos.y})`}
                className="map-node"
                onClick={() => setSelectedId(h.id)}
              >
                <circle
                  r={h.status === "DIVERT" || isSelected ? 22 : 16}
                  fill={color}
                  fillOpacity="0.16"
                  className="pulse-halo"
                />
                <circle
                  r={isSelected ? 10 : 8}
                  fill={color}
                  stroke="#080d1a"
                  strokeWidth="2.5"
                />
                <text y="-14" textAnchor="middle" className="map-node-label">
                  {h.id.replace("HOSP-", "")} ({h.congestion_index.toFixed(0)}%)
                </text>
              </g>
            );
          })}
        </svg>

        {selected && (
          <div className="map-inspector">
            <span className="chip">{selected.district}</span>
            <h3>{selected.name}</h3>
            <p className="muted small mono">{selected.id}</p>
            <div className="inspector-metrics">
              <div>
                <span className="stat-label">Congestion</span>
                <strong>{selected.congestion_index.toFixed(1)}%</strong>
              </div>
              <div>
                <span className="stat-label">Status</span>
                <strong>{selected.status}</strong>
              </div>
              <div>
                <span className="stat-label">Beds Free</span>
                <strong>
                  {selected.available_beds}/{selected.total_beds}
                </strong>
              </div>
              <div>
                <span className="stat-label">ICU Free</span>
                <strong>
                  {selected.icu_available}/{selected.icu_total}
                </strong>
              </div>
            </div>
            <p className="small muted">
              ER Wait: <strong>{selected.er_wait_minutes.toFixed(0)} min</strong> · Queue:{" "}
              <strong>{selected.ambulance_queue} ambulances</strong>
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
