'use client';

import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import type { CSSProperties } from 'react';
import { useParams } from 'next/navigation';

import { apiBaseUrl, request } from '@/lib/api';

type Item = { key: string; label: string; file: string; ready: boolean; detail: string };
type Status = { script_label: string; locked: boolean; components: Item[] };

const box: CSSProperties = { border: '1px solid #8884', borderRadius: 8, padding: 12, marginBottom: 12 };

export default function PackagePage() {
  const { projectId } = useParams<{ projectId: string }>();
  const base = `/projects/${projectId}/production-package`;
  const [status, setStatus] = useState<Status | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [includeRejected, setIncludeRejected] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const s = await request<Status>(base);
      setStatus(s);
      setSelected((prev) =>
        prev.length
          ? prev.filter((key) => s.components.some((c) => c.key === key && c.ready))
          : s.components.filter((c) => c.ready).map((c) => c.key),
      );
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [base]);

  useEffect(() => { void load(); }, [load]);

  const toggle = (key: string, on: boolean) =>
    setSelected(on ? [...selected, key] : selected.filter((k) => k !== key));

  async function download() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const response = await fetch(`${apiBaseUrl}${base}`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ selection: selected, include_rejected_shots: includeRejected }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(typeof body?.detail === 'string' ? body.detail : `Could not create the package (${response.status}).`);
      }
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = url;
      link.download = 'production-package.zip';
      link.click();
      URL.revokeObjectURL(url);
      setMessage('Package downloaded. Open README.txt inside to see what was included and what was missing.');
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (!status) return <main style={{ padding: 16 }}>{error ? <p role="alert" style={{ color: 'crimson' }}>{error}</p> : 'Loading...'}</main>;

  return (
    <main className="page-shell" style={{ maxWidth: 800, margin: '0 auto', padding: 16 }}>
      <h1>Final production package</h1>
      {error && <p role="alert" style={{ color: 'crimson' }}>{error}</p>}
      {message && <p>{message}</p>}
      <p>
        One download with everything the crew needs. Script source: <b>{status.script_label}</b>.{' '}
        <Link href={`/projects/${projectId}/production`}>Back to pre-production</Link>
      </p>
      {!status.locked && <p>The script is not locked yet. Lock it on the Shooting Script page to include the numbered shooting script.</p>}

      <section style={box}>
        {status.components.map((c) => (
          <label key={c.key} style={{ display: 'block', marginBottom: 8, opacity: c.ready ? 1 : 0.6 }}>
            <input type="checkbox" disabled={!c.ready} checked={selected.includes(c.key)}
              onChange={(e) => toggle(c.key, e.target.checked)} />{' '}
            <b>{c.label}</b> <small>({c.file})</small>
            <div style={{ marginLeft: 24, fontSize: 13 }}>{c.ready ? c.detail : `Not ready: ${c.detail}`}</div>
          </label>
        ))}
        <label style={{ display: 'block', marginTop: 8 }}>
          <input type="checkbox" checked={includeRejected} onChange={(e) => setIncludeRejected(e.target.checked)} />{' '}
          Include rejected shots in the shot list
        </label>
      </section>

      <button onClick={download} disabled={busy || selected.length === 0}>
        {busy ? 'Building package...' : 'Download package (.zip)'}
      </button>
      <p style={{ opacity: 0.8 }}>Large storyboards take a little longer to build. Images are shrunk to keep the file a sensible size.</p>
    </main>
  );
}
