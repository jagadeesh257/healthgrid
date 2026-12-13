import React from "react";

export default function AnalyticsCharts({ hospitals, patients, history = [] }) {
  const tiers = ["CRITICAL", "HIGH", "MODERATE", "LOW"];
  const tierCounts = tiers.map((tier) => ({
    tier,
    count: patients.filter((p) => p.urgency_tier === tier).length,
  }));
  const maxCount = Math.max(1, ...tierCounts.map((t) => t.count));

  // Build SVG polyline points for live network congestion trend
  const points =
    history.length > 1
      ? history
          .map((pt, idx) => {
            const x = (idx / (history.length - 1)) * 320;
            const y = 76 - Math.min(72, Math.max(6, (pt.congestion / 100) * 70));
            return `${x.toFixed(1)},${y.toFixed(1)}`;
          })
          .join(" ")
      : "0,40 320,40";

  const areaPoints = `0,80 ${points} 320,80`;

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h2>Real-Time Load Balance &amp; Severity Analytics</h2>
          <p className="muted">Live congestion wave, facility balance &amp; triage acuity stream</p>
        </div>
      </div>

      <div className="trend-box">
        <div className="trend-head">
          <span className="small muted">Network Congestion Trend (Rolling Stream)</span>
          <span className="small mono" style={{ color: "#38bdf8" }}>
            Latest: {history[history.length - 1]?.congestion ?? 0}% · ER Wait:{" "}
            {history[history.length - 1]?.erWait ?? 0}m
          </span>
        </div>
        <svg viewBox="0 0 320 82" className="trend-svg" preserveAspectRatio="none">
          <defs>
            <linearGradient id="trendGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.35" />
              <stop offset="100%" stopColor="#38bdf8" stopOpacity="0" />
            </linearGradient>
          </defs>
          <polygon points={areaPoints} fill="url(#trendGrad)" />
          <polyline
            points={points}
            fill="none"
            stroke="#38bdf8"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </div>

      <div className="charts-split">
        <div>
          <h3 className="chart-subtitle">Hospital Congestion vs. ER Wait</h3>
          <div className="bar-chart">
            {hospitals.map((h) => (
              <div key={h.id} className="bar-row">
                <span className="bar-label" title={h.name}>
                  {h.id.replace("HOSP-", "")}
                </span>
                <div className="bar-track">
                  <div
                    className="bar-fill animated-bar"
                    style={{
                      width: `${Math.min(100, h.congestion_index)}%`,
                      background:
                        h.congestion_index >= 85
                          ? "#ef4444"
                          : h.congestion_index >= 68
                            ? "#f59e0b"
                            : "#10b981",
                    }}
                  />
                </div>
                <span className="bar-val">
                  {h.congestion_index.toFixed(0)}% · {h.er_wait_minutes.toFixed(0)}m
                </span>
              </div>
            ))}
          </div>
        </div>

        <div>
          <h3 className="chart-subtitle">Recent Triage Acuity Breakdown</h3>
          <div className="bar-chart">
            {tierCounts.map((item) => (
              <div key={item.tier} className="bar-row">
                <span className="bar-label">{item.tier}</span>
                <div className="bar-track">
                  <div
                    className={`bar-fill animated-bar tier-${item.tier.toLowerCase()}`}
                    style={{ width: `${(item.count / maxCount) * 100}%` }}
                  />
                </div>
                <span className="bar-val">{item.count}</span>
              </div>
            ))}
          </div>

          <h3 className="chart-subtitle" style={{ marginTop: "1rem" }}>
            Latest Routed Patients
          </h3>
          <div className="patient-feed">
            {patients.slice(0, 5).map((p) => (
              <div key={p.id} className="patient-row">
                <span>
                  <strong>{p.patient_code}</strong> · {p.required_specialty}
                </span>
                <span className={`badge urgency-${p.urgency_tier.toLowerCase()}`}>
                  {p.urgency_tier} ({p.severity_score})
                </span>
                <span className="muted small">
                  → {p.recommended_hospital_id || "Pending"}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
