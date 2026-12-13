import React from "react";

export default function KpiCards({ overview }) {
  if (!overview) return null;

  const cards = [
    {
      label: "Load-Balance Efficiency",
      value: `${overview.load_balance_efficiency_pct}%`,
      sub: `${overview.total_hospitals} hospitals online`,
      tone: overview.load_balance_efficiency_pct >= 80 ? "emerald" : "amber",
    },
    {
      label: "Avg Network Congestion",
      value: `${overview.avg_network_congestion}%`,
      sub: `${overview.hospitals_overloaded} in surge / divert`,
      tone:
        overview.avg_network_congestion >= 75
          ? "crimson"
          : overview.avg_network_congestion >= 50
            ? "amber"
            : "emerald",
    },
    {
      label: "Available Beds / ICU",
      value: `${overview.total_available_beds} / ${overview.total_icu_available}`,
      sub: `Avg ER wait: ${overview.avg_er_wait_minutes} min`,
      tone: "cyan",
    },
    {
      label: "Patients Routed",
      value: overview.total_patients_routed,
      sub: `${overview.critical_patients_count} critical ESI cases`,
      tone: "indigo",
    },
    {
      label: "Active Alerts",
      value: overview.active_alerts_count,
      sub: `${overview.hdfs_batches_archived} HDFS batches archived`,
      tone: overview.active_alerts_count > 0 ? "crimson" : "emerald",
    },
  ];

  return (
    <section className="kpi-grid">
      {cards.map((c) => (
        <div key={c.label} className={`kpi-card tone-${c.tone}`}>
          <span className="kpi-label">{c.label}</span>
          <strong className="kpi-value">{c.value}</strong>
          <span className="kpi-sub">{c.sub}</span>
        </div>
      ))}
    </section>
  );
}
