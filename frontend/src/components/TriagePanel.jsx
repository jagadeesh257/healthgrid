import React, { useState } from "react";
import { api } from "../api/client";

const INITIAL_FORM = {
  patient_code: "PT-9042",
  age: 64,
  required_specialty: "cardiac",
  symptoms: "chest pain, shortness of breath",
  heart_rate: 132,
  spo2: 88.5,
  bp_systolic: 92,
  bp_diastolic: 60,
  temperature_c: 37.3,
  triage_level: 1,
  latitude: 37.7749,
  longitude: -122.4194,
};

export default function TriagePanel({ onRouted }) {
  const [form, setForm] = useState(INITIAL_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  function updateField(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const payload = {
        ...form,
        age: Number(form.age),
        heart_rate: Number(form.heart_rate),
        spo2: Number(form.spo2),
        bp_systolic: Number(form.bp_systolic),
        bp_diastolic: Number(form.bp_diastolic),
        temperature_c: Number(form.temperature_c),
        triage_level: Number(form.triage_level),
        latitude: Number(form.latitude),
        longitude: Number(form.longitude),
        symptoms: form.symptoms
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
      };
      const res = await api.triagePatient(payload);
      setResult(res);
      onRouted?.();
    } catch (err) {
      setError(err.message || "Failed to route patient");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h2>Smart Triage &amp; Hospital Recommendation</h2>
          <p className="muted">Severity analysis + congestion-aware dispatch engine</p>
        </div>
      </div>

      <form className="triage-form" onSubmit={handleSubmit}>
        <div className="form-grid">
          <label>
            Patient Code
            <input
              value={form.patient_code}
              onChange={(e) => updateField("patient_code", e.target.value)}
            />
          </label>
          <label>
            Specialty
            <select
              value={form.required_specialty}
              onChange={(e) => updateField("required_specialty", e.target.value)}
            >
              <option value="cardiac">Cardiac</option>
              <option value="trauma">Trauma</option>
              <option value="neuro">Neuro</option>
              <option value="respiratory">Respiratory</option>
              <option value="pediatric">Pediatric</option>
              <option value="general">General</option>
            </select>
          </label>
          <label>
            ESI Triage (1-5)
            <input
              type="number"
              min="1"
              max="5"
              value={form.triage_level}
              onChange={(e) => updateField("triage_level", e.target.value)}
            />
          </label>
          <label>
            Age
            <input
              type="number"
              min="0"
              max="120"
              value={form.age}
              onChange={(e) => updateField("age", e.target.value)}
            />
          </label>
          <label>
            Heart Rate (bpm)
            <input
              type="number"
              value={form.heart_rate}
              onChange={(e) => updateField("heart_rate", e.target.value)}
            />
          </label>
          <label>
            SpO2 (%)
            <input
              type="number"
              step="0.1"
              value={form.spo2}
              onChange={(e) => updateField("spo2", e.target.value)}
            />
          </label>
          <label>
            BP Systolic
            <input
              type="number"
              value={form.bp_systolic}
              onChange={(e) => updateField("bp_systolic", e.target.value)}
            />
          </label>
          <label>
            Temp (°C)
            <input
              type="number"
              step="0.1"
              value={form.temperature_c}
              onChange={(e) => updateField("temperature_c", e.target.value)}
            />
          </label>
        </div>

        <label className="full-width">
          Symptoms (comma-separated)
          <input
            value={form.symptoms}
            onChange={(e) => updateField("symptoms", e.target.value)}
          />
        </label>

        <button className="btn-primary" type="submit" disabled={submitting}>
          {submitting ? "Analyzing & Dispatching..." : "Analyze Severity & Recommend Hospital"}
        </button>
      </form>

      {error && <div className="error-box">{error}</div>}

      {result && (
        <div className="triage-result">
          <div className="result-head">
            <span className={`badge urgency-${result.severity.urgency_tier.toLowerCase()}`}>
              {result.severity.urgency_tier} · {result.severity.severity_score}/100
            </span>
            {result.alert_triggered && (
              <span className="badge badge-divert">Emergency Alert Dispatched</span>
            )}
          </div>
          <p className="small muted">{result.severity.risk_factors.join(" · ")}</p>

          {result.recommended_hospital && (
            <div className="rec-primary">
              <div className="rec-title">
                <strong>Primary Dispatch: {result.recommended_hospital.hospital_name}</strong>
                <span className="score-pill">
                  Score {result.recommended_hospital.overall_score}
                </span>
              </div>
              <p className="small">
                ETA {result.recommended_hospital.estimated_eta_min} min ·{" "}
                {result.recommended_hospital.reason}
              </p>
            </div>
          )}

          {result.alternatives?.length > 0 && (
            <div className="rec-alts">
              {result.alternatives.map((alt) => (
                <div key={alt.hospital_id} className="rec-alt-item">
                  <span>
                    Backup: <strong>{alt.hospital_name}</strong> ({alt.distance_km} km)
                  </span>
                  <span>Score {alt.overall_score}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
