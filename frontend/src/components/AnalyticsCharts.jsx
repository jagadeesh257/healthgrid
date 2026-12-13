import React from "react";

export default function AnalyticsCharts({ hospitals, patients }) {
  const tiers = ["CRITICAL", "HIGH", "MODERATE", "LOW"];
  const tierCounts = tiers.map((tier) => ({
    tier,
    count: patients.filter((p) => p.urgency_tier === tier).length,
  }));
  const maxCount = Math.max(1, ...tierCounts.map((t) => t.count));

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h2>Real-Time Load Balance &amp; Severity Distribution</h2>
          <p className="muted">Congestion balance across network &amp; recent triage stream</p>
        </div>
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
                    className="bar-fill"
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
                    className={`bar-fill tier-${item.tier.toLowerCase()}`}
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
