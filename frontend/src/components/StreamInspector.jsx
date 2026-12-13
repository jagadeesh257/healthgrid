import React, { useState } from "react";

const TOPICS = ["all", "patient-arrivals", "hospital-metrics", "emergency-alerts"];

export default function StreamInspector({ streamEvents, hospitals, paused, onTogglePause }) {
  const [topicFilter, setTopicFilter] = useState("all");

  const filtered =
    topicFilter === "all"
      ? streamEvents
      : streamEvents.filter((e) => e.topic === topicFilter);

  return (
    <div className="stream-layout">
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2>Apache Kafka &amp; Spark Structured Streaming Feed</h2>
            <p className="muted">
              Live topic partitions (`patient-arrivals`, `hospital-metrics`, `emergency-alerts`)
            </p>
          </div>
          <button className="btn-ghost" onClick={onTogglePause}>
            {paused ? "Resume Stream" : "Pause Stream"}
          </button>
        </div>

        <div className="filter-row">
          {TOPICS.map((t) => (
            <button
              key={t}
              className={`filter-pill ${topicFilter === t ? "active" : ""}`}
              onClick={() => setTopicFilter(t)}
            >
              {t}
            </button>
          ))}
        </div>

        <div className="stream-feed">
          {filtered.map((evt) => (
            <div key={evt.id} className="stream-event-card">
              <div className="stream-event-top">
                <span className={`badge topic-${evt.topic.replace("-", "_")}`}>
                  {evt.topic}
                </span>
                <span className="small muted mono">
                  partition={evt.partition} · offset={evt.offset} ·{" "}
                  {new Date(evt.timestamp).toLocaleTimeString()}
                </span>
              </div>
              <strong className="small">{evt.summary}</strong>
              <pre className="json-mini">{JSON.stringify(evt.payload)}</pre>
            </div>
          ))}
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <div>
            <h2>Spark 30s Windowed Aggregations</h2>
            <p className="muted">Rolling microbatch state persisted to PostgreSQL &amp; HDFS</p>
          </div>
        </div>
        <div className="window-table">
          <div className="window-head">
            <span>Hospital</span>
            <span>Status</span>
            <span>Congestion</span>
            <span>ER Wait</span>
            <span>ICU Free</span>
          </div>
          {hospitals.map((h) => (
            <div key={h.id} className="window-row">
              <span className="mono small">{h.id}</span>
              <span>{h.status}</span>
              <span>{h.congestion_index.toFixed(1)}%</span>
              <span>{h.er_wait_minutes.toFixed(1)}m</span>
              <span>
                {h.icu_available}/{h.icu_total}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
