import React, { useState } from "react";
import { api } from "../api/client";

export default function PipelineStatus({ archives, wsStatus, onFlushed }) {
  const [flushing, setFlushing] = useState(false);

  async function handleFlush() {
    setFlushing(true);
    try {
      await api.flushHdfs();
      onFlushed?.();
    } finally {
      setFlushing(false);
    }
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h2>Data Pipeline &amp; HDFS Archive</h2>
          <p className="muted">Kafka → Spark Streaming → PostgreSQL &amp; HDFS</p>
        </div>
        <button className="btn-ghost" onClick={handleFlush} disabled={flushing}>
          {flushing ? "Archiving..." : "Flush Snapshot to HDFS"}
        </button>
      </div>

      <div className="pipeline-pills">
        <span className="pipe-pill ok">Kafka Broker: Configured</span>
        <span className="pipe-pill ok">Spark Streaming: Active</span>
        <span className="pipe-pill ok">PostgreSQL: Connected</span>
        <span className={`pipe-pill ${wsStatus === "LIVE" ? "ok" : "warn"}`}>
          WebSocket: {wsStatus}
        </span>
      </div>

      <div className="archive-list">
        {archives.length === 0 && (
          <p className="muted small">No HDFS archive batches logged yet.</p>
        )}
        {archives.map((entry) => (
          <div key={entry.id} className="archive-row">
            <div>
              <strong>{entry.dataset}</strong>
              <p className="small muted mono">{entry.hdfs_path}</p>
            </div>
            <div className="archive-meta">
              <span className="chip">{entry.record_count} rows</span>
              <span className="small muted">{entry.storage_backend}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
