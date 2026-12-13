import React from "react";
import { api } from "../api/client";

export default function AlertsPanel({ alerts, onAcknowledge }) {
  async function handleAck(alertId) {
    try {
      await api.acknowledgeAlert(alertId, "Operations Center");
      onAcknowledge?.();
    } catch {
      // Handled by next poll
    }
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h2>Emergency Alert Queue</h2>
          <p className="muted">Critical vitals &amp; hospital diversion thresholds</p>
        </div>
        <span className="chip">
          {alerts.filter((a) => !a.acknowledged).length} Active
        </span>
      </div>

      <div className="alerts-list">
        {alerts.length === 0 && (
          <p className="muted small">No emergency alerts recorded yet.</p>
        )}
        {alerts.map((alert) => (
          <div
            key={alert.id}
            className={`alert-item ${alert.acknowledged ? "ack" : "active"}`}
          >
            <div className="alert-top">
              <span
                className={`badge ${
                  alert.severity === "CRITICAL" ? "badge-divert" : "badge-congested"
                }`}
              >
                {alert.alert_type}
              </span>
              {!alert.acknowledged ? (
                <button
                  className="btn-ghost"
                  onClick={() => handleAck(alert.id)}
                >
                  Acknowledge
                </button>
              ) : (
                <span className="small muted">Ack by {alert.acknowledged_by}</span>
              )}
            </div>
            <strong>{alert.title}</strong>
            <p className="small muted">{alert.message}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
