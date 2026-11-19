'use client';

import { useCallback, useEffect, useState } from 'react';
import type { CSSProperties } from 'react';
import { useParams } from 'next/navigation';

import { apiBaseUrl, request } from '@/lib/api';

type Stats = { changed_lines: number; new_scenes: number; omitted_scenes: number; deleted_lines: number };
type Revision = {
  number: number;
  color: string;
  reason: string;
  created_at: string | null;
  created_by: string;
  stats: Stats;
};
type SceneRow = { number: string; text: string; omitted: boolean };
type Detail = Revision & { scenes: SceneRow[] };
type State = {
  locked: boolean;
  working_scene_count: number;
  next_color: string;
  current: Revision | null;
  pending: Stats | null;
  revisions: Revision[];
};

const CHIPS: Record<string, string> = {
  White: '#ffffff', Blue: '#b8d8ff', Pink: '#ffc2d6', Yellow: '#fff7a8', Green: '#c8f0c8',
  Goldenrod: '#f0d27a', Buff: '#f2e3bd', Salmon: '#ffc0b0', Cherry: '#f2909f',
};
const chip = (name: string) => CHIPS[name.split(' ').pop() ?? 'White'] ?? '#ffffff';

const box: CSSProperties = { border: '1px solid #8884', borderRadius: 8, padding: 12, marginBottom: 12 };
const row: CSSProperties = { display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', marginBottom: 8 };
const cell: CSSProperties = { padding: '4px 8px', borderBottom: '1px solid #8884', textAlign: 'left', verticalAlign: 'top' };

function fmt(date: string | null) {
  return date ? new Date(date).toLocaleDateString() : '';
}
function describe(stats: Stats) {
  const parts = [
    `${stats.changed_lines} changed lines`,
    `${stats.new_scenes} new scenes`,
    `${stats.omitted_scenes} omitted scenes`,
  ];
  if (stats.deleted_lines) parts.push(`${stats.deleted_lines} deleted lines`);
  return parts.join(', ');
}

export default function ShootingScriptPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const base = `/projects/${projectId}/shooting-script`;
  const [state, setState] = useState<State | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [reason, setReason] = useState('');
  const [lockNote, setLockNote] = useState('Original locked script');
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setState(await request<State>(base));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [base]);

  useEffect(() => { void load(); }, [load]);

  async function lock() {
    if (!confirm('Lock the script? This creates the official White revision with numbered scenes. It cannot be undone or edited.')) return;
    try {
      await request(`${base}/lock`, { method: 'POST', body: JSON.stringify({ reason: lockNote }) });
      setMessage('Script locked. Scenes are numbered.');
      setError(null);
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function issue() {
    try {
      const created = await request<Detail>(`${base}/revisions`, {
        method: 'POST',
        body: JSON.stringify({ reason }),
      });
      setReason('');
      setDetail(created);
      setMessage(`${created.color} revision issued.`);
      setError(null);
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function view(number: number) {
    try {
      setDetail(await request<Detail>(`${base}/revisions/${number}`));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function download(number: number, revisedOnly: boolean) {
    try {
      const response = await fetch(`${apiBaseUrl}${base}/revisions/${number}/pdf?revised_only=${revisedOnly}`, {
        credentials: 'include',
      });
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(typeof body?.detail === 'string' ? body.detail : 'Could not create the PDF.');
      }
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = url;
      link.download = `shooting-script-rev-${number}${revisedOnly ? '-revised-pages' : ''}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const hasPending = !!state?.pending && Object.values(state.pending).some((value) => value > 0);

  return (
    <main style={{ maxWidth: 1000, margin: '0 auto', padding: 16 }}>
      <h1>Shooting script</h1>
      {error && <p role="alert" style={{ color: 'crimson' }}>{error}</p>}
      {message && <p>{message}</p>}

      {state && !state.locked && (
        <section style={box}>
          <h2>Lock the script</h2>
          <p>
            Locking numbers every scene (1, 2, 3...) and creates the official White revision. Your screenplay has{' '}
            <b>{state.working_scene_count}</b> scene headings. After locking, keep writing in the Screenplay editor and
            issue revisions here when you are ready.
          </p>
          <div style={row}>
            <input style={{ width: 320 }} value={lockNote} onChange={(e) => setLockNote(e.target.value)} />
            <button onClick={lock} disabled={state.working_scene_count === 0}>Lock script and number scenes</button>
          </div>
        </section>
      )}

      {state?.locked && state.current && (
        <>
          <section style={box}>
            <h2>
              Current revision:{' '}
              <span style={{ background: chip(state.current.color), color: '#000', padding: '0 8px', borderRadius: 4 }}>
                {state.current.color} (#{state.current.number})
              </span>
            </h2>
            <p>
              Issued {fmt(state.current.created_at)} by {state.current.created_by}: {state.current.reason}
            </p>
            <h3>Changes in the working script since this revision</h3>
            <p>{state.pending ? describe(state.pending) : 'No screenplay found.'}</p>
            <label style={{ display: 'block' }}>
              Reason for the {state.next_color} revision
              <textarea style={{ display: 'block', width: '100%' }} rows={2} value={reason}
                onChange={(e) => setReason(e.target.value)} placeholder="For example: Director's notes after the table read" />
            </label>
            <button style={{ marginTop: 8 }} onClick={issue} disabled={!hasPending || reason.trim().length < 3}>
              Issue {state.next_color} revision
            </button>
          </section>

          <section style={box}>
            <h2>Revision history</h2>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr>{['#', 'Color', 'Date', 'By', 'Reason', 'Changes', ''].map((h) => <th key={h} style={cell}>{h}</th>)}</tr>
              </thead>
              <tbody>
                {state.revisions.map((r) => (
                  <tr key={r.number}>
                    <td style={cell}>{r.number}</td>
                    <td style={cell}>
                      <span style={{ background: chip(r.color), color: '#000', padding: '0 6px', borderRadius: 4 }}>{r.color}</span>
                    </td>
                    <td style={cell}>{fmt(r.created_at)}</td>
                    <td style={cell}>{r.created_by}</td>
                    <td style={cell}>{r.reason}</td>
                    <td style={cell}>{r.number === 0 ? 'Original lock' : describe(r.stats)}</td>
                    <td style={cell}>
                      <button onClick={() => view(r.number)}>Scenes</button>{' '}
                      <button onClick={() => download(r.number, false)}>PDF</button>{' '}
                      {r.number > 0 && <button onClick={() => download(r.number, true)}>Revised pages</button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}

      {detail && (
        <section style={box}>
          <h2>Scenes in {detail.color} revision (#{detail.number})</h2>
          <ul style={{ listStyle: 'none', padding: 0 }}>
            {detail.scenes.map((s, index) => (
              <li key={`${s.number}-${index}`} style={{ opacity: s.omitted ? 0.55 : 1 }}>
                <b>{s.number}</b> {s.omitted ? 'OMITTED' : s.text}
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}
