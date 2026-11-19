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
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status})`);
  }
  return body as T;
}

type Line = {
  id: number; department: string; description: string; quantity: number; unit: string;
  unit_cost_minor: number; total_minor: number; status: string;
};
type Summary = {
  subtotal_minor: number; contingency_minor: number; total_minor: number;
  confirmed_minor: number; estimated_minor: number;
  by_department: Record<string, number>; average_per_shooting_day_minor: number | null;
};
type BudgetPayload = {
  budget: { currency: string; contingency_percent: number; notes: string };
  lines: Line[]; summary: Summary;
};
type Scene = { id: number; scene_number: number; heading: string; pages: number };
type Day = {
  id: number; day_number: number; shoot_date: string | null; location: string;
  call_time: string; wrap_time: string; status: string; scenes: Scene[]; pages: number;
};
type Schedule = { days: Day[]; unscheduled: Scene[] };
type Sheet = { project_title: string; day: Day; data: Record<string, unknown> };
type Tab = "budget" | "schedule" | "callsheet";

const CURRENCIES = ["NGN", "USD", "GBP"];
const SHEET_FIELDS: [string, string][] = [
  ["crew_call", "Crew call time"],
  ["weather", "Weather forecast"],
  ["nearest_hospital", "Nearest hospital or clinic"],
  ["parking", "Parking and base camp"],
  ["emergency_contact", "Emergency contact"],
  ["department_notes", "Department notes"],
];

const box: CSSProperties = { border: "1px solid #8884", borderRadius: 8, padding: 12, marginBottom: 12 };
const row: CSSProperties = { display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center", marginBottom: 8 };
const cell: CSSProperties = { padding: "4px 8px", borderBottom: "1px solid #8884", textAlign: "left" };

function money(minor: number, currency: string) {
  return new Intl.NumberFormat("en", { style: "currency", currency }).format(minor / 100);
}

export default function PlanningPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const base = `/projects/${projectId}/production`;
  const [tab, setTab] = useState<Tab>("budget");
  const [budget, setBudget] = useState<BudgetPayload | null>(null);
  const [schedule, setSchedule] = useState<Schedule | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [maxPages, setMaxPages] = useState(5);
  const [form, setForm] = useState({ department: "", description: "", quantity: "1", unit: "item", cost: "0", status: "estimate" });
  const [sheet, setSheet] = useState<Sheet | null>(null);

  const load = useCallback(async () => {
    try {
      const [b, s] = await Promise.all([
        api<BudgetPayload>(`${base}/budget`),
        api<Schedule>(`${base}/schedule`),
      ]);
      setBudget(b);
      setSchedule(s);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [base]);

  useEffect(() => { void load(); }, [load]);

  async function act(fn: () => Promise<unknown>) {
    setError(null);
    try { await fn(); await load(); } catch (e) { setError((e as Error).message); }
  }

  const post = (path: string, body?: unknown) =>
    api(`${base}${path}`, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
  const patch = (path: string, body: unknown) => api(`${base}${path}`, { method: "PATCH", body: JSON.stringify(body) });
  const setScenes = (day: Day, ids: number[]) =>
    act(() => api(`${base}/schedule/days/${day.id}/scenes`, { method: "PUT", body: JSON.stringify({ scene_ids: ids }) }));

  async function openSheet(dayId: number) {
    try { setSheet(await api<Sheet>(`${base}/schedule/days/${dayId}/call-sheet`)); setError(null); }
    catch (e) { setError((e as Error).message); }
  }
  async function saveSheet() {
    if (!sheet) return;
    try {
      setSheet(await api<Sheet>(`${base}/schedule/days/${sheet.day.id}/call-sheet`, {
        method: "PUT", body: JSON.stringify({ data: sheet.data }),
      }));
      setError(null);
    } catch (e) { setError((e as Error).message); }
  }

  const currency = budget?.budget.currency ?? "NGN";
  const hasDays = (schedule?.days.length ?? 0) > 0;

  return (
    <main style={{ maxWidth: 1000, margin: "0 auto", padding: 16 }}>
      <style>{`@media print { .no-print { display: none !important; } }`}</style>
      <h1 className="no-print">Production planning</h1>
      <div className="no-print" style={row}>
        {(["budget", "schedule", "callsheet"] as Tab[]).map((t) => (
          <button key={t} onClick={() => setTab(t)} disabled={tab === t}>
            {t === "callsheet" ? "Call sheets" : t[0].toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>
      {error && <p role="alert" style={{ color: "crimson" }}>{error}</p>}

      {tab === "budget" && budget && (
        <section className="no-print">
          <div style={row}>
            <label>Currency{" "}
              <select value={currency} onChange={(e) => act(() => patch("/budget", { currency: e.target.value }))}>
                {CURRENCIES.map((c) => <option key={c}>{c}</option>)}
              </select>
            </label>
            <label>Contingency %{" "}
              <input type="number" min={0} max={100} style={{ width: 70 }}
                key={budget.budget.contingency_percent} defaultValue={budget.budget.contingency_percent}
                onBlur={(e) => act(() => patch("/budget", { contingency_percent: Number(e.target.value) }))} />
            </label>
            <button onClick={() => act(() => post("/budget/starter-lines"))}>Add starter lines</button>
          </div>
          <p style={{ opacity: 0.7 }}>
            ScriptIt does not know real prices. Enter your own figures and mark each as estimate, quoted or confirmed.
          </p>

          <div style={box}>
            <div style={row}>
              <input placeholder="Department" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })} />
              <input placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              <input type="number" min={0} style={{ width: 70 }} value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} />
              <input style={{ width: 70 }} value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} />
              <input type="number" min={0} style={{ width: 110 }} value={form.cost} onChange={(e) => setForm({ ...form, cost: e.target.value })} />
              <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                <option>estimate</option><option>quoted</option><option>confirmed</option>
              </select>
              <button onClick={() => act(() => post("/budget/lines", {
                department: form.department || "Unassigned", description: form.description,
                quantity: Number(form.quantity) || 0, unit: form.unit || "item",
                unit_cost_minor: Math.round((Number(form.cost) || 0) * 100), status: form.status,
              }))}>Add line</button>
            </div>
            <small>Unit cost is in {currency} (major units, for example 1500.50).</small>
          </div>

          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead><tr>
              {["Department", "Description", "Qty", "Unit cost", "Total", "Status", ""].map((h) => <th key={h} style={cell}>{h}</th>)}
            </tr></thead>
            <tbody>
              {budget.lines.map((l) => (
                <tr key={l.id}>
                  <td style={cell}>{l.department}</td>
                  <td style={cell}>{l.description}</td>
                  <td style={cell}>{l.quantity} {l.unit}</td>
                  <td style={cell}>
                    <input type="number" min={0} style={{ width: 110 }}
                      key={l.unit_cost_minor} defaultValue={l.unit_cost_minor / 100}
                      onBlur={(e) => act(() => patch(`/budget/lines/${l.id}`, { unit_cost_minor: Math.round((Number(e.target.value) || 0) * 100) }))} />
                  </td>
                  <td style={cell}>{money(l.total_minor, currency)}</td>
                  <td style={cell}>
                    <select value={l.status} onChange={(e) => act(() => patch(`/budget/lines/${l.id}`, { status: e.target.value }))}>
                      <option>estimate</option><option>quoted</option><option>confirmed</option>
                    </select>
                  </td>
                  <td style={cell}><button onClick={() => act(() => api(`${base}/budget/lines/${l.id}`, { method: "DELETE" }))}>Delete</button></td>
                </tr>
              ))}
            </tbody>
          </table>

          <div style={{ ...box, marginTop: 12 }}>
            <p>Subtotal: <b>{money(budget.summary.subtotal_minor, currency)}</b></p>
            <p>Contingency ({budget.budget.contingency_percent}%): <b>{money(budget.summary.contingency_minor, currency)}</b></p>
            <p>Total: <b>{money(budget.summary.total_minor, currency)}</b></p>
            <p>Quoted or confirmed: {money(budget.summary.confirmed_minor, currency)} | Still estimates: {money(budget.summary.estimated_minor, currency)}</p>
            {budget.summary.average_per_shooting_day_minor !== null &&
              <p>Average per shooting day: {money(budget.summary.average_per_shooting_day_minor, currency)}</p>}
            <ul>{Object.entries(budget.summary.by_department).map(([d, v]) => <li key={d}>{d}: {money(v, currency)}</li>)}</ul>
          </div>
        </section>
      )}

      {tab === "schedule" && schedule && (
        <section className="no-print">
          <div style={row}>
            <label>Max pages per day{" "}
              <input type="number" min={1} max={20} style={{ width: 70 }} value={maxPages} onChange={(e) => setMaxPages(Number(e.target.value) || 5)} />
            </label>
            <button onClick={() => {
              if (hasDays && !confirm("Rebuild the schedule? This deletes all current days, call sheets and day reports.")) return;
              void act(() => post("/schedule/suggest", { max_pages_per_day: maxPages, replace: hasDays }));
            }}>Suggest schedule from breakdown</button>
            <button onClick={() => act(() => post("/schedule/days", {}))}>Add day</button>
          </div>
          <p style={{ opacity: 0.7 }}>
            Suggestions group scenes by location and day or night using whole-page estimates. Adjust everything by hand.
          </p>

          {schedule.days.map((d) => (
            <div key={d.id} style={box}>
              <div style={row}>
                <b>Day {d.day_number}</b>
                <input type="date" key={d.shoot_date ?? "none"} defaultValue={d.shoot_date ?? ""}
                  onBlur={(e) => act(() => patch(`/schedule/days/${d.id}`, { shoot_date: e.target.value || null }))} />
                <input placeholder="Location" key={d.location} defaultValue={d.location}
                  onBlur={(e) => act(() => patch(`/schedule/days/${d.id}`, { location: e.target.value }))} />
                <input placeholder="Call" style={{ width: 70 }} key={d.call_time} defaultValue={d.call_time}
                  onBlur={(e) => act(() => patch(`/schedule/days/${d.id}`, { call_time: e.target.value }))} />
                <select value={d.status} onChange={(e) => act(() => patch(`/schedule/days/${d.id}`, { status: e.target.value }))}>
                  <option>planned</option><option>shot</option><option>cancelled</option>
                </select>
                <span>{d.pages} pages</span>
                <button onClick={() => { setTab("callsheet"); void openSheet(d.id); }}>Call sheet</button>
                <button onClick={() => { if (confirm("Delete this day and its call sheet and report?")) void act(() => api(`${base}/schedule/days/${d.id}`, { method: "DELETE" })); }}>Delete</button>
              </div>
              <ul>
                {d.scenes.map((s) => (
                  <li key={s.id}>
                    Scene {s.scene_number}: {s.heading}{" "}
                    <button onClick={() => setScenes(d, d.scenes.filter((x) => x.id !== s.id).map((x) => x.id))}>Remove</button>
                  </li>
                ))}
              </ul>
            </div>
          ))}

          {schedule.unscheduled.length > 0 && (
            <div style={box}>
              <b>Unscheduled scenes</b>
              <ul>
                {schedule.unscheduled.map((s) => (
                  <li key={s.id}>
                    Scene {s.scene_number}: {s.heading}{" "}
                    <select value="" onChange={(e) => {
                      const day = schedule.days.find((d) => d.id === Number(e.target.value));
                      if (day) void setScenes(day, [...day.scenes.map((x) => x.id), s.id]);
                    }}>
                      <option value="">Add to day...</option>
                      {schedule.days.map((d) => <option key={d.id} value={d.id}>Day {d.day_number}</option>)}
                    </select>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      {tab === "callsheet" && schedule && (
        <section>
          <div className="no-print" style={row}>
            <select value={sheet?.day.id ?? ""} onChange={(e) => e.target.value && openSheet(Number(e.target.value))}>
              <option value="">Choose a shooting day...</option>
              {schedule.days.map((d) => <option key={d.id} value={d.id}>Day {d.day_number} {d.shoot_date ?? ""}</option>)}
            </select>
            {sheet && <button onClick={saveSheet}>Save</button>}
            {sheet && <button onClick={() => window.print()}>Print or save as PDF</button>}
          </div>
          {sheet && (
            <div style={box}>
              <h2>{sheet.project_title}: Call sheet</h2>
              <p>
                Day {sheet.day.day_number} | {sheet.day.shoot_date ?? "date not set"} | {sheet.day.location} | Call {sheet.day.call_time || "-"}
              </p>
              <h3>Scenes</h3>
              <ul>{sheet.day.scenes.map((s) => <li key={s.id}>Scene {s.scene_number}: {s.heading}</li>)}</ul>
              {SHEET_FIELDS.map(([key, label]) => (
                <label key={key} style={{ display: "block", marginBottom: 8 }}>
                  {label}
                  <textarea style={{ display: "block", width: "100%" }} rows={key === "department_notes" ? 4 : 2}
                    value={String(sheet.data[key] ?? "")}
                    onChange={(e) => setSheet({ ...sheet, data: { ...sheet.data, [key]: e.target.value } })} />
                </label>
              ))}
            </div>
          )}
        </section>
      )}
    </main>
  );
}
