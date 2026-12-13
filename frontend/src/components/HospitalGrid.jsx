import React from "react";

const STATUS_COLORS = {
  NORMAL: "badge-normal",
  ELEVATED: "badge-elevated",
  CONGESTED: "badge-congested",
  DIVERT: "badge-divert",
};

export default function HospitalGrid({ hospitals }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h2>Hospital Capacity &amp; Congestion Matrix</h2>
          <p className="muted">Live telemetry from Kafka &amp; Spark Streaming</p>
        </div>
        <span className="chip">{hospitals.length} Facilities</span>
      </div>

      <div className="hospital-grid">
        {hospitals.map((h) => {
          const barColor =
            h.congestion_index >= 85
              ? "#ef4444"
              : h.congestion_index >= 68
                ? "#f59e0b"
                : h.congestion_index >= 45
                  ? "#38bdf8"
                  : "#10b981";

          return (
            <div key={h.id} className="hospital-card">
              <div className="hospital-top">
                <div>
                  <h3>{h.name}</h3>
                  <span className="muted small">
                    {h.district} · {h.id}
                  </span>
                </div>
                <span className={`badge ${STATUS_COLORS[h.status] || "badge-normal"}`}>
                  {h.status}
                </span>
              </div>

              <div className="congestion-bar-wrap">
                <div className="congestion-row">
                  <span>Congestion Index</span>
                  <strong>{h.congestion_index.toFixed(1)}%</strong>
                </div>
                <div className="progress-track">
                  <div
                    className="progress-fill"
                    style={{
                      width: `${Math.min(100, h.congestion_index)}%`,
                      backgroundColor: barColor,
                    }}
                  />
                </div>
              </div>

              <div className="hospital-stats">
                <div>
                  <span className="stat-label">Beds</span>
                  <strong>
                    {h.available_beds}/{h.total_beds}
                  </strong>
                </div>
                <div>
                  <span className="stat-label">ICU</span>
                  <strong>
                    {h.icu_available}/{h.icu_total}
                  </strong>
                </div>
                <div>
                  <span className="stat-label">ER Wait</span>
                  <strong>{h.er_wait_minutes.toFixed(0)}m</strong>
                </div>
                <div>
                  <span className="stat-label">Ambulances</span>
                  <strong>{h.ambulance_queue}</strong>
                </div>
              </div>

              <div className="tag-row">
                {(h.specialties || []).map((spec) => (
                  <span key={spec} className="spec-tag">
                    {spec}
                  </span>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
