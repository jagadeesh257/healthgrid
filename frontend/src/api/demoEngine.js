// Client-side healthcare streaming and load-balancing engine for standalone
// browser execution (mirrors FastAPI, Kafka, Spark Streaming, and HDFS logic).

const HIGH_RISK_SYMPTOMS = new Set([
  "chest pain",
  "shortness of breath",
  "stroke symptoms",
  "severe bleeding",
  "unconscious",
  "seizure",
  "anaphylaxis",
  "cardiac arrest",
]);

function haversineKm(lat1, lon1, lat2, lon2) {
  const r = 6371.0;
  const toRad = (deg) => (deg * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return Number((r * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a))).toFixed(2));
}

function computeCongestion(totalBeds, availBeds, icuTotal, icuAvail, erWait, queue) {
  const bedOcc = ((totalBeds - Math.min(availBeds, totalBeds)) / Math.max(1, totalBeds)) * 100;
  const icuOcc =
    icuTotal > 0
      ? ((icuTotal - Math.min(icuAvail, icuTotal)) / Math.max(1, icuTotal)) * 100
      : bedOcc;
  const waitPressure = Math.min(100, (erWait / 90) * 100);
  const queuePressure = Math.min(100, queue * 14);
  const congestion = Number(
    Math.min(100, 0.4 * bedOcc + 0.3 * icuOcc + 0.2 * waitPressure + 0.1 * queuePressure).toFixed(2)
  );
  let status = "NORMAL";
  if (congestion >= 85 || availBeds === 0) status = "DIVERT";
  else if (congestion >= 68) status = "CONGESTED";
  else if (congestion >= 45) status = "ELEVATED";
  return { congestion_index: congestion, status };
}

function analyzeSeverity(patient) {
  const riskFactors = [];
  const esiBase = { 1: 68, 2: 50, 3: 32, 4: 18, 5: 8 }[patient.triage_level] || 32;
  let score = esiBase;

  if (patient.triage_level <= 2) riskFactors.push(`High-acuity ESI level ${patient.triage_level}`);
  if (patient.spo2 < 88) {
    score += 24;
    riskFactors.push(`Critical hypoxemia (SpO2 ${patient.spo2.toFixed(1)}%)`);
  } else if (patient.spo2 < 92) {
    score += 14;
    riskFactors.push(`Low oxygen saturation (SpO2 ${patient.spo2.toFixed(1)}%)`);
  }
  if (patient.heart_rate >= 135 || patient.heart_rate <= 42) {
    score += 16;
    riskFactors.push(`Severe heart rate abnormality (${patient.heart_rate} bpm)`);
  } else if (patient.heart_rate >= 115 || patient.heart_rate <= 50) {
    score += 8;
    riskFactors.push(`Abnormal heart rate (${patient.heart_rate} bpm)`);
  }
  if (patient.bp_systolic < 85 || patient.bp_systolic >= 195) {
    score += 15;
    riskFactors.push(`Critical blood pressure (${patient.bp_systolic}/${patient.bp_diastolic || 70} mmHg)`);
  } else if (patient.bp_systolic < 95 || patient.bp_systolic >= 165) {
    score += 7;
    riskFactors.push(`Elevated/low blood pressure (${patient.bp_systolic}/${patient.bp_diastolic || 70} mmHg)`);
  }
  if (patient.temperature_c >= 39.8 || patient.temperature_c <= 35.0) {
    score += 9;
    riskFactors.push(`Critical temperature (${patient.temperature_c.toFixed(1)}°C)`);
  } else if (patient.temperature_c >= 38.5) {
    score += 4;
    riskFactors.push(`High fever (${patient.temperature_c.toFixed(1)}°C)`);
  }
  if (patient.age >= 75 || patient.age <= 3) {
    score += 6;
    riskFactors.push(`Vulnerable age bracket (${patient.age} yrs)`);
  }
  const matched = (patient.symptoms || [])
    .map((s) => s.trim().toLowerCase())
    .filter((s) => HIGH_RISK_SYMPTOMS.has(s));
  if (matched.length) {
    score += Math.min(12, matched.length * 5);
    riskFactors.push(`High-risk symptoms: ${matched.join(", ")}`);
  }

  const bounded = Number(Math.min(100, Math.max(0, score)).toFixed(2));
  let urgency_tier = "LOW";
  if (bounded >= 75 || patient.triage_level === 1 || patient.spo2 < 88) urgency_tier = "CRITICAL";
  else if (bounded >= 52 || patient.triage_level === 2) urgency_tier = "HIGH";
  else if (bounded >= 28) urgency_tier = "MODERATE";

  const icu_required = urgency_tier === "CRITICAL" || patient.spo2 < 90 || patient.bp_systolic < 85;
  if (!riskFactors.length) riskFactors.push("Vitals within stable baseline parameters");

  return { severity_score: bounded, urgency_tier, icu_required, risk_factors: riskFactors };
}

function recommendHospitals(patient, severity, hospitals) {
  const reqSpec = (patient.required_specialty || "general").trim().toLowerCase();
  const isCritical = severity.urgency_tier === "CRITICAL" || severity.urgency_tier === "HIGH";

  return hospitals
    .map((h) => {
      const distance_km = haversineKm(patient.latitude, patient.longitude, h.latitude, h.longitude);
      const travelMin = 2.0 + distance_km * 1.43;
      const estimated_eta_min = Number((travelMin + h.er_wait_minutes * (isCritical ? 0.25 : 0.65)).toFixed(1));
      const specialty_match = reqSpec === "general" || (h.specialties || []).includes(reqSpec);

      let score = 100;
      if (severity.urgency_tier === "CRITICAL") {
        score -= h.congestion_index * 0.32;
        score -= Math.min(35, travelMin * 1.35);
        score -= Math.min(15, h.er_wait_minutes * 0.18);
        score += specialty_match ? 18 : -22;
        if (severity.icu_required) score += h.icu_available > 0 ? 16 : -38;
      } else {
        score -= h.congestion_index * 0.52;
        score -= Math.min(28, travelMin * 0.9);
        score -= Math.min(25, h.er_wait_minutes * 0.35);
        score += specialty_match ? 14 : -12;
      }
      if (h.available_beds <= 0) score -= 45;
      else if (h.available_beds <= 5) score -= 12;
      if (h.status === "DIVERT") score -= 20;

      const reasons = [
        specialty_match ? `${patient.required_specialty} ready` : "general ED fallback",
        ...(severity.icu_required
          ? [h.icu_available > 0 ? `${h.icu_available} ICU beds free` : "no ICU beds"]
          : []),
        `${h.congestion_index.toFixed(0)}% congestion`,
        `${distance_km.toFixed(1)} km away`,
      ];

      return {
        hospital_id: h.id,
        hospital_name: h.name,
        district: h.district,
        overall_score: Number(Math.max(0, Math.min(100, score)).toFixed(2)),
        congestion_index: h.congestion_index,
        hospital_status: h.status,
        distance_km,
        estimated_eta_min,
        er_wait_minutes: h.er_wait_minutes,
        available_beds: h.available_beds,
        icu_available: h.icu_available,
        specialty_match,
        reason: reasons.join(" · "),
      };
    })
    .sort((a, b) => b.overall_score - a.overall_score)
    .slice(0, 3);
}

const state = {
  initialized: false,
  offset: 100,
  hospitals: [
    {
      id: "HOSP-METRO-01",
      name: "Metro General Trauma Center",
      district: "Downtown Core",
      latitude: 37.7793,
      longitude: -122.4193,
      total_beds: 320,
      available_beds: 58,
      icu_total: 48,
      icu_available: 9,
      er_wait_minutes: 24,
      ambulance_queue: 2,
      specialties: ["cardiac", "trauma", "neuro", "respiratory", "general"],
    },
    {
      id: "HOSP-STJUDE-02",
      name: "St. Jude Regional Medical",
      district: "North Bay",
      latitude: 37.8012,
      longitude: -122.4368,
      total_beds: 260,
      available_beds: 92,
      icu_total: 36,
      icu_available: 14,
      er_wait_minutes: 14,
      ambulance_queue: 1,
      specialties: ["cardiac", "respiratory", "pediatric", "general"],
    },
    {
      id: "HOSP-PACIFIC-03",
      name: "Pacific Heart & Neuro Institute",
      district: "Westside",
      latitude: 37.7621,
      longitude: -122.4581,
      total_beds: 210,
      available_beds: 26,
      icu_total: 40,
      icu_available: 4,
      er_wait_minutes: 38,
      ambulance_queue: 4,
      specialties: ["cardiac", "neuro", "general"],
    },
    {
      id: "HOSP-HARBOR-04",
      name: "Harborview Emergency Hospital",
      district: "East Harbor",
      latitude: 37.7524,
      longitude: -122.3921,
      total_beds: 180,
      available_beds: 74,
      icu_total: 24,
      icu_available: 11,
      er_wait_minutes: 12,
      ambulance_queue: 0,
      specialties: ["trauma", "pediatric", "respiratory", "general"],
    },
    {
      id: "HOSP-VALLEY-05",
      name: "Valley Crest Community Care",
      district: "South Valley",
      latitude: 37.7311,
      longitude: -122.4312,
      total_beds: 150,
      available_beds: 68,
      icu_total: 18,
      icu_available: 8,
      er_wait_minutes: 11,
      ambulance_queue: 1,
      specialties: ["pediatric", "general", "respiratory"],
    },
    {
      id: "HOSP-APEX-06",
      name: "Apex Trauma & Critical Care",
      district: "Midtown",
      latitude: 37.7715,
      longitude: -122.4045,
      total_beds: 240,
      available_beds: 19,
      icu_total: 44,
      icu_available: 2,
      er_wait_minutes: 51,
      ambulance_queue: 5,
      specialties: ["trauma", "cardiac", "neuro", "general"],
    },
  ],
  patients: [],
  alerts: [],
  archives: [],
  streamEvents: [],
  congestionHistory: [],
};

function pushStreamEvent(topic, summary, payload) {
  state.offset += 1;
  state.streamEvents.unshift({
    id: `EVT-${state.offset}`,
    offset: state.offset,
    partition: state.offset % 3,
    topic,
    summary,
    payload,
    timestamp: new Date().toISOString(),
  });
  if (state.streamEvents.length > 40) state.streamEvents.pop();
}

function recordCongestionPoint() {
  const avg = Number(
    (
      state.hospitals.reduce((acc, h) => acc + h.congestion_index, 0) /
      Math.max(1, state.hospitals.length)
    ).toFixed(1)
  );
  const avgWait = Number(
    (
      state.hospitals.reduce((acc, h) => acc + h.er_wait_minutes, 0) /
      Math.max(1, state.hospitals.length)
    ).toFixed(1)
  );
  state.congestionHistory.push({
    time: new Date().toLocaleTimeString([], { hour12: false, minute: "2-digit", second: "2-digit" }),
    congestion: avg,
    erWait: avgWait,
  });
  if (state.congestionHistory.length > 18) state.congestionHistory.shift();
}

function ensureSeeded() {
  if (state.initialized) return;
  state.initialized = true;
  state.hospitals = state.hospitals.map((h) => ({
    ...h,
    ...computeCongestion(h.total_beds, h.available_beds, h.icu_total, h.icu_available, h.er_wait_minutes, h.ambulance_queue),
    updated_at: new Date().toISOString(),
  }));

  for (let i = 0; i < 6; i += 1) {
    state.congestionHistory.push({
      time: `00:0${i}:00`,
      congestion: Number((54 + Math.sin(i * 0.9) * 6).toFixed(1)),
      erWait: Number((24 + Math.cos(i * 0.8) * 4).toFixed(1)),
    });
  }

  const presets = [
    { patient_code: "PT-4102", age: 68, required_specialty: "cardiac", symptoms: ["chest pain", "shortness of breath"], heart_rate: 132, spo2: 87.5, bp_systolic: 92, bp_diastolic: 58, temperature_c: 37.1, triage_level: 1, latitude: 37.7749, longitude: -122.4194 },
    { patient_code: "PT-4103", age: 44, required_specialty: "trauma", symptoms: ["severe bleeding"], heart_rate: 118, spo2: 94.2, bp_systolic: 98, bp_diastolic: 64, temperature_c: 36.8, triage_level: 2, latitude: 37.768, longitude: -122.41 },
    { patient_code: "PT-4104", age: 9, required_specialty: "pediatric", symptoms: ["fever"], heart_rate: 108, spo2: 97.8, bp_systolic: 104, bp_diastolic: 66, temperature_c: 39.1, triage_level: 3, latitude: 37.745, longitude: -122.43 },
  ];
  presets.forEach((p) => demoEngine.triagePatient(p));
  demoEngine.flushHdfs();
}

export const demoEngine = {
  tickStream() {
    ensureSeeded();
    state.hospitals = state.hospitals.map((h) => {
      const avail = Math.max(0, Math.min(h.total_beds, h.available_beds + Math.floor(Math.random() * 5) - 2));
      const icu = Math.max(0, Math.min(h.icu_total, h.icu_available + Math.floor(Math.random() * 3) - 1));
      const wait = Number(Math.max(6, Math.min(92, h.er_wait_minutes + (Math.random() * 6 - 3))).toFixed(1));
      const queue = Math.max(0, Math.min(7, h.ambulance_queue + Math.floor(Math.random() * 3) - 1));
      return {
        ...h,
        available_beds: avail,
        icu_available: icu,
        er_wait_minutes: wait,
        ambulance_queue: queue,
        ...computeCongestion(h.total_beds, avail, h.icu_total, icu, wait, queue),
        updated_at: new Date().toISOString(),
      };
    });

    const sampleHosp = state.hospitals[Math.floor(Math.random() * state.hospitals.length)];
    pushStreamEvent(
      "hospital-metrics",
      `${sampleHosp.id} · ${sampleHosp.congestion_index}% congestion · ${sampleHosp.available_beds} beds`,
      {
        hospital_id: sampleHosp.id,
        congestion_index: sampleHosp.congestion_index,
        icu_available: sampleHosp.icu_available,
        er_wait_minutes: sampleHosp.er_wait_minutes,
        status: sampleHosp.status,
      }
    );

    const specs = [
      ["cardiac", ["chest pain"], 1, 134, 88.2, 92, 58, 37.1],
      ["neuro", ["stroke symptoms"], 1, 110, 93.4, 184, 102, 36.9],
      ["respiratory", ["shortness of breath"], 2, 116, 90.1, 124, 78, 38.6],
      ["trauma", ["severe bleeding"], 2, 124, 93.8, 94, 60, 36.8],
      ["general", ["abdominal pain"], 4, 84, 98.5, 120, 76, 37.2],
    ];
    const [spec, symptoms, esi, hr, spo2, sys, dia, temp] = specs[Math.floor(Math.random() * specs.length)];
    demoEngine.triagePatient({
      patient_code: `PT-${Math.floor(1000 + Math.random() * 9000)}`,
      age: Math.floor(12 + Math.random() * 72),
      required_specialty: spec,
      symptoms,
      heart_rate: hr,
      spo2,
      bp_systolic: sys,
      bp_diastolic: dia,
      temperature_c: temp,
      triage_level: esi,
      latitude: Number((37.755 + Math.random() * 0.04).toFixed(4)),
      longitude: Number((-122.445 + Math.random() * 0.045).toFixed(4)),
    });

    recordCongestionPoint();
  },

  getHospitals() {
    ensureSeeded();
    return [...state.hospitals].sort((a, b) => a.congestion_index - b.congestion_index);
  },

  getRecentPatients(limit = 15) {
    ensureSeeded();
    return state.patients.slice(0, limit);
  },

  getAlerts() {
    ensureSeeded();
    return state.alerts.slice(0, 20);
  },

  getStreamEvents() {
    ensureSeeded();
    return state.streamEvents;
  },

  getCongestionHistory() {
    ensureSeeded();
    return state.congestionHistory;
  },

  acknowledgeAlert(alertId, acknowledgedBy = "Operations Center") {
    ensureSeeded();
    const target = state.alerts.find((a) => a.id === alertId);
    if (target) {
      target.acknowledged = true;
      target.acknowledged_by = acknowledgedBy;
      target.acknowledged_at = new Date().toISOString();
    }
    return target;
  },

  triagePatient(payload) {
    ensureSeeded();
    const severity = analyzeSeverity(payload);
    const recs = recommendHospitals(payload, severity, state.hospitals);
    const top = recs[0] || null;
    const eventId = `PAT-${Math.random().toString(16).slice(2, 12).toUpperCase()}`;

    const event = {
      id: eventId,
      ...payload,
      severity_score: severity.severity_score,
      urgency_tier: severity.urgency_tier,
      recommended_hospital_id: top ? top.hospital_id : null,
      recommendation_score: top ? top.overall_score : null,
      estimated_eta_min: top ? top.estimated_eta_min : null,
      created_at: new Date().toISOString(),
    };
    state.patients.unshift(event);
    if (state.patients.length > 50) state.patients.pop();

    pushStreamEvent(
      "patient-arrivals",
      `${payload.patient_code} (${severity.urgency_tier}) → ${top?.hospital_id || "Pending"}`,
      {
        patient_code: payload.patient_code,
        specialty: payload.required_specialty,
        severity_score: severity.severity_score,
        routed_to: top?.hospital_id,
      }
    );

    let alertId = null;
    if (severity.urgency_tier === "CRITICAL" || payload.spo2 < 90) {
      alertId = `ALT-${Math.random().toString(16).slice(2, 12).toUpperCase()}`;
      const alertObj = {
        id: alertId,
        alert_type: "CRITICAL_PATIENT",
        severity: "CRITICAL",
        hospital_id: top?.hospital_id || null,
        patient_event_id: eventId,
        title: `Critical Triage ${payload.patient_code} (${payload.required_specialty.toUpperCase()})`,
        message: `Severity ${severity.severity_score}/100 | SpO2 ${payload.spo2}% | HR ${payload.heart_rate} bpm | Routed to ${top?.hospital_name || "Pending"}`,
        acknowledged: false,
        acknowledged_by: null,
        created_at: new Date().toISOString(),
      };
      state.alerts.unshift(alertObj);
      if (state.alerts.length > 30) state.alerts.pop();

      pushStreamEvent(
        "emergency-alerts",
        `CRITICAL: ${payload.patient_code} dispatched to ${top?.hospital_name || "Pending"}`,
        { alert_id: alertId, severity: severity.severity_score, spo2: payload.spo2 }
      );
    }

    return {
      patient_event_id: eventId,
      patient_code: payload.patient_code,
      severity,
      recommended_hospital: top,
      alternatives: recs.slice(1),
      alert_triggered: alertId !== null,
      alert_id: alertId,
    };
  },

  getHdfsArchives() {
    ensureSeeded();
    return state.archives.slice(0, 8);
  },

  flushHdfs() {
    const dt = new Date().toISOString().slice(0, 10);
    const entry = {
      id: `HDFS-${Math.random().toString(16).slice(2, 12).toUpperCase()}`,
      dataset: "hospital_snapshots",
      hdfs_path: `/healthgrid/hospital_snapshots/dt=${dt}/snapshot_${Date.now().toString().slice(-5)}.jsonl`,
      record_count: state.hospitals.length,
      storage_backend: "webhdfs",
      created_at: new Date().toISOString(),
    };
    state.archives.unshift(entry);
    if (state.archives.length > 20) state.archives.pop();
    return entry;
  },

  getOverview() {
    ensureSeeded();
    const total_hospitals = state.hospitals.length;
    const overloaded = state.hospitals.filter((h) => h.status === "CONGESTED" || h.status === "DIVERT").length;
    const avgCong = Number(
      (state.hospitals.reduce((acc, h) => acc + h.congestion_index, 0) / total_hospitals).toFixed(1)
    );
    const avgWait = Number(
      (state.hospitals.reduce((acc, h) => acc + h.er_wait_minutes, 0) / total_hospitals).toFixed(1)
    );
    const variance =
      state.hospitals.reduce((acc, h) => acc + (h.congestion_index - avgCong) ** 2, 0) / total_hospitals;
    const efficiency = Number(Math.max(40, Math.min(99.5, 100 - Math.sqrt(variance) * 1.15)).toFixed(1));

    return {
      total_hospitals,
      hospitals_overloaded: overloaded,
      total_patients_routed: state.patients.length,
      critical_patients_count: state.patients.filter((p) => p.urgency_tier === "CRITICAL").length,
      active_alerts_count: state.alerts.filter((a) => !a.acknowledged).length,
      avg_network_congestion: avgCong,
      avg_er_wait_minutes: avgWait,
      total_available_beds: state.hospitals.reduce((acc, h) => acc + h.available_beds, 0),
      total_icu_available: state.hospitals.reduce((acc, h) => acc + h.icu_available, 0),
      load_balance_efficiency_pct: efficiency,
      hdfs_batches_archived: state.archives.length,
    };
  },
};
