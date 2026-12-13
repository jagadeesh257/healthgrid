import React, { useCallback, useEffect, useState } from "react";
import { api, createLiveSocket } from "./api/client";
import KpiCards from "./components/KpiCards";
import NetworkMap from "./components/NetworkMap";
import HospitalGrid from "./components/HospitalGrid";
import TriagePanel from "./components/TriagePanel";
import AlertsPanel from "./components/AlertsPanel";
import AnalyticsCharts from "./components/AnalyticsCharts";
import PipelineStatus from "./components/PipelineStatus";
import StreamInspector from "./components/StreamInspector";
import ApiExplorer from "./components/ApiExplorer";

const TABS = [
  { id: "command", label: "Command Center" },
  { id: "stream", label: "Kafka & Spark Stream" },
  { id: "api", label: "API & HDFS Explorer" },
];

export default function App() {
  const [activeTab, setActiveTab] = useState("command");
  const [paused, setPaused] = useState(false);
  const [overview, setOverview] = useState(null);
  const [hospitals, setHospitals] = useState([]);
  const [patients, setPatients] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [archives, setArchives] = useState([]);
  const [streamEvents, setStreamEvents] = useState([]);
  const [history, setHistory] = useState([]);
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
      setStreamEvents([...api.getStreamEvents()]);
      setHistory([...api.getCongestionHistory()]);
    } catch {
      // Retry on next stream tick
    }
  }, []);

  useEffect(() => {
    refreshAll();
    if (paused) return undefined;
    const timer = setInterval(refreshAll, 4500);
    const ws = createLiveSocket(() => refreshAll(), setWsStatus);
    return () => {
      clearInterval(timer);
      ws.close();
    };
  }, [refreshAll, paused]);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="ecg-badge" aria-hidden="true">
            <svg viewBox="0 0 48 24" className="ecg-svg">
              <polyline
                points="0,12 11,12 15,4 20,21 25,2 29,16 33,12 48,12"
                fill="none"
                stroke="#10b981"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="ecg-line"
              />
            </svg>
          </div>
          <div>
            <h1>HEALTHGRID</h1>
            <p className="muted small">
              Real-Time Healthcare Load Balancing · Kafka · Spark Streaming · FastAPI
            </p>
          </div>
        </div>

        <nav className="nav-tabs" aria-label="Dashboard Views">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              className={`nav-tab ${activeTab === tab.id ? "active" : ""}`}
              onClick={() => setActiveTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </nav>

        <div className="topbar-right">
          <span className={`live-pill ${wsStatus === "LIVE" || wsStatus === "LIVE STREAM" ? "live" : ""}`}>
            <span className="pulse-dot" /> {paused ? "PAUSED" : wsStatus}
          </span>
          <button className="btn-ghost" onClick={refreshAll}>
            Refresh
          </button>
        </div>
      </header>

      <main className="content">
        <KpiCards overview={overview} />

        {activeTab === "command" && (
          <div className="main-grid">
            <div className="col-wide">
              <NetworkMap hospitals={hospitals} patients={patients} />
              <HospitalGrid hospitals={hospitals} />
              <AnalyticsCharts
                hospitals={hospitals}
                patients={patients}
                history={history}
              />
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
        )}

        {activeTab === "stream" && (
          <StreamInspector
            streamEvents={streamEvents}
            hospitals={hospitals}
            paused={paused}
            onTogglePause={() => setPaused((p) => !p)}
          />
        )}

        {activeTab === "api" && <ApiExplorer onExecuted={refreshAll} />}
      </main>
    </div>
  );
}
