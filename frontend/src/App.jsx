import React, { useCallback, useEffect, useState } from "react";
import { api, createLiveSocket } from "./api/client";
import KpiCards from "./components/KpiCards";
import HospitalGrid from "./components/HospitalGrid";
import TriagePanel from "./components/TriagePanel";
import AlertsPanel from "./components/AlertsPanel";
import AnalyticsCharts from "./components/AnalyticsCharts";
import PipelineStatus from "./components/PipelineStatus";

export default function App() {
  const [overview, setOverview] = useState(null);
  const [hospitals, setHospitals] = useState([]);
  const [patients, setPatients] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [archives, setArchives] = useState([]);
  const [wsStatus, setWsStatus] = useState("CONNECTING");

  const refreshAll = useCallback(async () => {
    try {
      const [ov, hosp, pat, al, arch] = await Promise.all([
        api.getOverview(),
        api.getHospitals(),
        api.getRecentPatients(15),
        api.getAlerts(),
        api.getHdfsArchives(),
      ]);
      setOverview(ov);
      setHospitals(hosp);
      setPatients(pat);
      setAlerts(al);
      setArchives(arch);
    } catch {
      // Retry on next interval or WebSocket event
    }
  }, []);

  useEffect(() => {
    refreshAll();
    const timer = setInterval(refreshAll, 5000);
    const ws = createLiveSocket(() => refreshAll(), setWsStatus);
    return () => {
      clearInterval(timer);
      ws.close();
    };
  }, [refreshAll]);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-dot" />
          <div>
            <h1>HEALTHGRID</h1>
            <p className="muted small">
              Real-Time Healthcare Load Balancing · Kafka · Spark Streaming · FastAPI
            </p>
          </div>
        </div>
        <div className="topbar-right">
          <span className={`live-pill ${wsStatus === "LIVE" || wsStatus === "LIVE STREAM" ? "live" : ""}`}>
            ● {wsStatus}
          </span>
          <button className="btn-ghost" onClick={refreshAll}>
            Refresh
          </button>
        </div>
      </header>

      <main className="content">
        <KpiCards overview={overview} />

        <div className="main-grid">
          <div className="col-wide">
            <HospitalGrid hospitals={hospitals} />
            <AnalyticsCharts hospitals={hospitals} patients={patients} />
          </div>
          <div className="col-side">
            <TriagePanel onRouted={refreshAll} />
            <AlertsPanel alerts={alerts} onAcknowledge={refreshAll} />
            <PipelineStatus
              archives={archives}
              wsStatus={wsStatus}
              onFlushed={refreshAll}
            />
          </div>
        </div>
      </main>
    </div>
  );
}
