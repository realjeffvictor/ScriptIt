'use client';

import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import type { CSSProperties } from 'react';
import { useParams } from 'next/navigation';

import { request } from '@/lib/api';

type Member = { id: number; email: string; role: string; status: string; last_active_at: string | null };
type SceneRow = { id: number; scene_number?: number; heading?: string; status?: string; approval_state?: string };
type Activity = { id: number; action: string; details: string; actor_email: string; created_at: string };
type Dashboard = {
  project_title: string;
  selected_version_id: number | null;
  selected_version_label: string | null;
  scene_count: number;
  approved_scene_count: number;
  team: Member[];
  scenes: SceneRow[];
  activity: Activity[];
};
type Tab = 'team' | 'breakdown' | 'lists' | 'activity';

const ROLES = [
  'Producer', 'Executive Producer', 'Director', 'Assistant Director', 'Production Manager',
  'Script Supervisor', 'Cinematographer', 'Writer', 'Co-writer', 'Reviewer',
];

const box: CSSProperties = { border: '1px solid #8884', borderRadius: 8, padding: 12, marginBottom: 12 };
const row: CSSProperties = { display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', marginBottom: 8 };
const cell: CSSProperties = { padding: '4px 8px', borderBottom: '1px solid #8884', textAlign: 'left', verticalAlign: 'top' };

function findUrls(value: unknown, found: string[] = []): string[] {
  if (typeof value === 'string' && /^https?:\/\//.test(value)) found.push(value);
  else if (Array.isArray(value)) value.forEach((item) => findUrls(item, found));
  else if (value && typeof value === 'object') Object.values(value).forEach((item) => findUrls(item, found));
  return found;
}

function itemLabel(item: unknown): string {
  if (item && typeof item === 'object') {
    const record = item as Record<string, unknown>;
    const name = record.name ?? record.title ?? record.character ?? record.location;
    if (name) return `${String(name)}${record.quantity ? ` x${String(record.quantity)}` : ''}`;
  }
  return typeof item === 'string' ? item : JSON.stringify(item);
}

function Lists({ data }: { data: unknown }) {
  if (!data || typeof data !== 'object' || Object.keys(data).length === 0) {
    return <p>No element lists yet. Run the breakdown first.</p>;
  }
  return (
    <>
      {Object.entries(data as Record<string, unknown>).map(([key, value]) => (
        <div key={key} style={box}>
          <b>{key.replace(/[_-]/g, ' ')}</b>
          {Array.isArray(value) ? (
            <ul>{value.map((item, index) => <li key={index}>{itemLabel(item)}</li>)}</ul>
          ) : (
            <pre style={{ whiteSpace: 'pre-wrap' }}>{JSON.stringify(value, null, 2)}</pre>
          )}
        </div>
      ))}
    </>
  );
}

export default function PreProductionPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const base = `/projects/${projectId}/production`;
  const [tab, setTab] = useState<Tab>('team');
  const [data, setData] = useState<Dashboard | null>(null);
  const [lists, setLists] = useState<unknown>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [invite, setInvite] = useState({ email: '', role: 'Producer', message: '' });

  const load = useCallback(async () => {
    try {
      setData(await request<Dashboard>(base));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [base]);

  useEffect(() => { void load(); }, [load]);

  async function loadLists() {
    try {
      setLists(await request<unknown>(`${base}/element-lists`));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  useEffect(() => { if (tab === 'lists') void loadLists(); }, [tab]); // eslint-disable-line react-hooks/exhaustive-deps

  async function act(fn: () => Promise<unknown>, success?: string) {
    setError(null);
    setMessage(null);
    setBusy(true);
    try {
      await fn();
      if (success) setMessage(success);
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function sendInvite() {
    setError(null);
    setMessage(null);
    try {
      const result = await request<unknown>(`${base}/team/invitations`, {
        method: 'POST',
        body: JSON.stringify(invite),
      });
      const links = findUrls(result);
      setMessage(
        links.length
          ? `Invitation created. Copy this link and send it: ${links.join(' ')}`
          : 'Invitation created. If email is not configured, ask me for the invite-link step.',
      );
      setInvite({ email: '', role: invite.role, message: '' });
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const id = projectId;
  return (
    <main className="page-shell" style={{ maxWidth: 1000, margin: '0 auto', padding: 16 }}>
      <h1>Pre-production{data ? `: ${data.project_title}` : ''}</h1>
      <div style={row}>
        <Link href={`/projects/${id}/planning`}>Budget, schedule and call sheets</Link>
        <Link href={`/projects/${id}/planning/reports`}>Day reports</Link>
        <Link href={`/projects/${id}/shooting-script`}>Shooting script</Link>
        <Link href={`/projects/${id}/package`}>Final production package</Link>
      </div>
      {error && <p role="alert" style={{ color: 'crimson' }}>{error}</p>}
      {message && <p>{message}</p>}

      <div style={row}>
        {(['team', 'breakdown', 'lists', 'activity'] as Tab[]).map((t) => (
          <button key={t} onClick={() => setTab(t)} disabled={tab === t}>
            {t === 'lists' ? 'Element lists' : t[0].toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>

      {tab === 'team' && data && (
        <section>
          <div style={box}>
            <h2>Invite a team member</h2>
            <div style={row}>
              <input type="email" placeholder="Email" value={invite.email}
                onChange={(e) => setInvite({ ...invite, email: e.target.value })} />
              <select value={invite.role} onChange={(e) => setInvite({ ...invite, role: e.target.value })}>
                {ROLES.map((r) => <option key={r}>{r}</option>)}
              </select>
              <input placeholder="Message (optional)" style={{ width: 260 }} value={invite.message}
                onChange={(e) => setInvite({ ...invite, message: e.target.value })} />
              <button onClick={sendInvite} disabled={!invite.email.includes('@')}>Invite</button>
            </div>
            <small>Each role starts with default permissions. You can change them on the server side for now.</small>
          </div>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr>{['Email', 'Role', 'Status', 'Last active', ''].map((h) => <th key={h} style={cell}>{h}</th>)}</tr></thead>
            <tbody>
              {data.team.map((m) => (
                <tr key={m.id}>
                  <td style={cell}>{m.email}</td>
                  <td style={cell}>{m.role}</td>
                  <td style={cell}>{m.status}</td>
                  <td style={cell}>{m.last_active_at ? new Date(m.last_active_at).toLocaleDateString() : 'never'}</td>
                  <td style={cell}>
                    {m.status === 'active'
                      ? <button disabled={busy} onClick={() => act(() => request(`${base}/team/${m.id}`, { method: 'PATCH', body: JSON.stringify({ status: 'revoked' }) }), 'Access revoked.')}>Revoke</button>
                      : <button disabled={busy} onClick={() => act(() => request(`${base}/team/${m.id}`, { method: 'PATCH', body: JSON.stringify({ status: 'active' }) }), 'Access restored.')}>Restore</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {data.team.length === 0 && <p>No team members yet.</p>}
        </section>
      )}

      {tab === 'breakdown' && data && (
        <section>
          <div style={box}>
            <p>
              Script version used: <b>{data.selected_version_label ?? 'none found'}</b>. Scenes: {data.scene_count},
              approved: {data.approved_scene_count}.
            </p>
            <button disabled={busy || !data.selected_version_id}
              onClick={() => act(() => request(`${base}/breakdown/analyse`, { method: 'POST', body: JSON.stringify({}) }), 'Breakdown updated. Review each scene and approve it.')}>
              {data.scene_count ? 'Re-run breakdown' : 'Run script breakdown'}
            </button>
            {!data.selected_version_id && <p>Save a version of the screenplay first, then come back.</p>}
          </div>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr>{['#', 'Scene', 'Status', 'Approval', ''].map((h) => <th key={h} style={cell}>{h}</th>)}</tr></thead>
            <tbody>
              {data.scenes.map((s) => (
                <tr key={s.id}>
                  <td style={cell}>{s.scene_number}</td>
                  <td style={cell}>{s.heading}</td>
                  <td style={cell}>{s.status}</td>
                  <td style={cell}>{s.approval_state}</td>
                  <td style={cell}>
                    {s.approval_state !== 'approved' && (
                      <button disabled={busy}
                        onClick={() => act(() => request(`${base}/breakdown/${s.id}`, { method: 'PATCH', body: JSON.stringify({ approval_state: 'approved', status: 'approved' }) }))}>
                        Approve
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {tab === 'lists' && <section><Lists data={lists} /></section>}

      {tab === 'activity' && data && (
        <section>
          {data.activity.length === 0 && <p>No activity yet.</p>}
          <ul>
            {data.activity.map((a) => (
              <li key={a.id}>
                {new Date(a.created_at).toLocaleString()}: {a.actor_email}, {a.action}{a.details ? ` (${a.details})` : ''}
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}
