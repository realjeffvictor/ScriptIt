"use client";

import { useCallback, useEffect, useState } from "react";
import type { CSSProperties } from "react";
import { useParams } from "next/navigation";

const API = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/api\/v1\/?$/, "");

async function api<T = unknown>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API}/api/v1${path}`, {
    credentials: "include",
    ...init,
    headers: { "Content-Type": "application/json" },
  });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status})`);
  }
  return body as T;
}

type Scene = { id: number; scene_number: number; heading: string; pages: number };
type Day = {
  id: number; day_number: number; shoot_date: string | null; location: string;
  call_time: string; wrap_time: string; scenes: Scene[]; pages: number;
};
type ReportData = {
  scenes_completed: number[]; scenes_partial: number[]; pages_shot: string; setups: string;
  overtime_minutes: number; incidents: string; notes: string;
};
type Report = { project_title: string; day: Day; data: ReportData };

const box: CSSProperties = { border: "1px solid #8884", borderRadius: 8, padding: 12, marginBottom: 12 };
const row: CSSProperties = { display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center", marginBottom: 8 };

export default function DayReportsPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const base = `/projects/${projectId}/production`;
  const [days, setDays] = useState<Day[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const loadDays = useCallback(async () => {
    try {
      const schedule = await api<{ days: Day[] }>(`${base}/schedule`);
      setDays(schedule.days);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [base]);

  useEffect(() => { void loadDays(); }, [loadDays]);

  async function openReport(dayId: number) {
    setMessage(null);
    try {
      setReport(await api<Report>(`${base}/schedule/days/${dayId}/report`));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function save() {
    if (!report) return;
    try {
      setReport(await api<Report>(`${base}/schedule/days/${report.day.id}/report`, {
        method: "PUT", body: JSON.stringify({ data: report.data }),
      }));
      setMessage("Saved.");
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  function setField<K extends keyof ReportData>(key: K, value: ReportData[K]) {
    if (!report) return;
    setReport({ ...report, data: { ...report.data, [key]: value } });
  }

  function mark(sceneId: number, kind: "scenes_completed" | "scenes_partial") {
    if (!report) return;
    const other = kind === "scenes_completed" ? "scenes_partial" : "scenes_completed";
    const current = report.data[kind];
    const next = current.includes(sceneId) ? current.filter((id) => id !== sceneId) : [...current, sceneId];
    setReport({
      ...report,
      data: { ...report.data, [kind]: next, [other]: report.data[other].filter((id) => id !== sceneId) },
    });
  }

  return (
    <main style={{ maxWidth: 900, margin: "0 auto", padding: 16 }}>
      <style>{`@media print { .no-print { display: none !important; } }`}</style>
      <h1 className="no-print">Shooting day reports</h1>
      {error && <p role="alert" style={{ color: "crimson" }}>{error}</p>}

      <div className="no-print" style={row}>
        <select value={report?.day.id ?? ""} onChange={(e) => e.target.value && openReport(Number(e.target.value))}>
          <option value="">Choose a shooting day...</option>
          {days.map((d) => (
            <option key={d.id} value={d.id}>Day {d.day_number} {d.shoot_date ?? ""} {d.location}</option>
          ))}
        </select>
        {report && <button onClick={save}>Save</button>}
        {report && <button onClick={() => window.print()}>Print or save as PDF</button>}
        {message && <span>{message}</span>}
      </div>
      {days.length === 0 && !error && (
        <p>No shooting days yet. Create them under Production planning, then Schedule.</p>
      )}

      {report && (
        <div style={box}>
          <h2>{report.project_title}: Day report</h2>
          <p>
            Day {report.day.day_number} | {report.day.shoot_date ?? "date not set"} | {report.day.location} | Call{" "}
            {report.day.call_time || "-"} | Wrap {report.day.wrap_time || "-"}
          </p>

          <h3>Scenes</h3>
          {report.day.scenes.length === 0 && <p>No scenes are scheduled for this day.</p>}
          {report.day.scenes.map((s) => (
            <div key={s.id} style={row}>
              <span style={{ minWidth: 280 }}>Scene {s.scene_number}: {s.heading}</span>
              <label>
                <input type="checkbox" checked={report.data.scenes_completed.includes(s.id)}
                  onChange={() => mark(s.id, "scenes_completed")} /> Completed
              </label>
              <label>
                <input type="checkbox" checked={report.data.scenes_partial.includes(s.id)}
                  onChange={() => mark(s.id, "scenes_partial")} /> Partial
              </label>
            </div>
          ))}

          <div style={row}>
            <label>Pages shot{" "}
              <input style={{ width: 90 }} value={report.data.pages_shot}
                onChange={(e) => setField("pages_shot", e.target.value)} />
            </label>
            <label>Setups{" "}
              <input style={{ width: 90 }} value={report.data.setups}
                onChange={(e) => setField("setups", e.target.value)} />
            </label>
            <label>Overtime (minutes){" "}
              <input type="number" min={0} style={{ width: 90 }} value={report.data.overtime_minutes}
                onChange={(e) => setField("overtime_minutes", Math.max(0, Number(e.target.value) || 0))} />
            </label>
          </div>

          <label style={{ display: "block", marginBottom: 8 }}>
            Incidents and safety notes
            <textarea style={{ display: "block", width: "100%" }} rows={3} value={report.data.incidents}
              onChange={(e) => setField("incidents", e.target.value)} />
          </label>
          <label style={{ display: "block" }}>
            Notes (what is left to reshoot, problems, tomorrow's plan)
            <textarea style={{ display: "block", width: "100%" }} rows={4} value={report.data.notes}
              onChange={(e) => setField("notes", e.target.value)} />
          </label>
        </div>
      )}
    </main>
  );
}
