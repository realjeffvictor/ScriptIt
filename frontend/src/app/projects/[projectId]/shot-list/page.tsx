'use client';

import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import type { CSSProperties } from 'react';
import { useParams } from 'next/navigation';

import { request } from '@/lib/api';

type Shot = {
  id: number; scene_ref: string; scene_heading: string; shot_number: number; shot_size: string;
  camera_angle: string; camera_movement: string; subject: string; action: string; composition: string;
  lens: string; lighting: string; duration_seconds: number; audio: string; purpose: string; notes: string;
  status: string; source: string; scene_missing: boolean;
};
type State = {
  scenes: { ref: string; heading: string }[];
  shots: Shot[];
  source_label: string;
  locked: boolean;
};
type Draft = Pick<Shot, 'shot_size' | 'camera_angle' | 'camera_movement' | 'subject' | 'action' | 'composition' | 'lens' | 'lighting' | 'duration_seconds' | 'audio' | 'purpose' | 'notes'>;

const SIZES = ['Extreme Wide Shot', 'Wide Shot', 'Medium Wide Shot', 'Medium Shot', 'Medium Close-Up', 'Close-Up', 'Extreme Close-Up', 'Over-the-Shoulder', 'Point-of-View', 'Two-Shot', 'Establishing Shot', 'Insert Shot'];
const ANGLES = ['Eye level', 'Low angle', 'High angle', 'Dutch angle', 'Overhead'];
const MOVES = ['Static', 'Pan', 'Tilt', 'Dolly in', 'Dolly out', 'Tracking', 'Handheld', 'Crane', 'Zoom'];

const box: CSSProperties = { border: '1px solid #8884', borderRadius: 8, padding: 12, marginBottom: 12 };
const row: CSSProperties = { display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', marginBottom: 8 };
const label: CSSProperties = { display: 'block', fontSize: 13, flex: '1 1 200px' };
const wide: CSSProperties = { display: 'block', width: '100%' };

function ShotCard(props: {
  shot: Shot; busy: boolean;
  onSave: (patch: Draft) => void; onStatus: (status: string) => void;
  onMove: (dir: -1 | 1) => void; onDelete: () => void;
}) {
  const { shot, busy } = props;
  const [d, setD] = useState<Draft>({
    shot_size: shot.shot_size, camera_angle: shot.camera_angle, camera_movement: shot.camera_movement,
    subject: shot.subject, action: shot.action, composition: shot.composition, lens: shot.lens,
    lighting: shot.lighting, duration_seconds: shot.duration_seconds, audio: shot.audio,
    purpose: shot.purpose, notes: shot.notes,
  });
  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setD({ ...d, [key]: value });
  const tint = shot.status === 'approved' ? '#2e7d3222' : shot.status === 'rejected' ? '#c6282822' : 'transparent';

  return (
    <div style={{ ...box, background: tint }}>
      <div style={row}>
        <b>Shot {shot.scene_ref}-{shot.shot_number}</b>
        <span>[{shot.status}]{shot.source === 'suggested' ? ' (starter suggestion)' : shot.source === 'ai' ? ' (AI suggestion)' : ''}</span>
        <button disabled={busy} onClick={() => props.onMove(-1)}>Up</button>
        <button disabled={busy} onClick={() => props.onMove(1)}>Down</button>
      </div>
      <div style={row}>
        <label style={label}>Shot size
          <select style={wide} value={d.shot_size} onChange={(e) => set('shot_size', e.target.value)}>
            {[d.shot_size, ...SIZES.filter((s) => s !== d.shot_size)].map((s) => <option key={s}>{s}</option>)}
          </select>
        </label>
        <label style={label}>Camera angle
          <input style={wide} list="angles" value={d.camera_angle} onChange={(e) => set('camera_angle', e.target.value)} />
        </label>
        <label style={label}>Camera movement
          <input style={wide} list="moves" value={d.camera_movement} onChange={(e) => set('camera_movement', e.target.value)} />
        </label>
        <label style={label}>Lens
          <input style={wide} value={d.lens} onChange={(e) => set('lens', e.target.value)} />
        </label>
        <label style={{ ...label, flex: '0 1 110px' }}>Seconds (est.)
          <input style={wide} type="number" min={0} value={d.duration_seconds}
            onChange={(e) => set('duration_seconds', Math.max(0, Number(e.target.value) || 0))} />
        </label>
      </div>
      <label style={label}>Subject
        <input style={wide} value={d.subject} onChange={(e) => set('subject', e.target.value)} />
      </label>
      <label style={label}>Dramatic purpose
        <textarea style={wide} rows={2} value={d.purpose} onChange={(e) => set('purpose', e.target.value)} />
      </label>
      <div style={row}>
        <label style={label}>Action
          <textarea style={wide} rows={3} value={d.action} onChange={(e) => set('action', e.target.value)} />
        </label>
        <label style={label}>Composition
          <textarea style={wide} rows={3} value={d.composition} onChange={(e) => set('composition', e.target.value)} />
        </label>
      </div>
      <div style={row}>
        <label style={label}>Lighting
          <textarea style={wide} rows={2} value={d.lighting} onChange={(e) => set('lighting', e.target.value)} />
        </label>
        <label style={label}>Audio
          <textarea style={wide} rows={2} value={d.audio} onChange={(e) => set('audio', e.target.value)} />
        </label>
        <label style={label}>Production notes
          <textarea style={wide} rows={2} value={d.notes} onChange={(e) => set('notes', e.target.value)} />
        </label>
      </div>
      <div style={row}>
        <button disabled={busy} onClick={() => props.onSave(d)}>Save</button>
        <button disabled={busy || shot.status === 'approved'} onClick={() => props.onStatus('approved')}>Approve</button>
        <button disabled={busy || shot.status === 'rejected'} onClick={() => props.onStatus('rejected')}>Reject</button>
        <button disabled={busy || shot.status === 'proposed'} onClick={() => props.onStatus('proposed')}>Back to proposed</button>
        <button disabled={busy} onClick={() => { if (confirm('Delete this shot?')) props.onDelete(); }}>Delete</button>
      </div>
    </div>
  );
}

export default function ShotListPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const base = `/projects/${projectId}/shot-list`;
  const [state, setState] = useState<State | null>(null);
  const [scene, setScene] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const s = await request<State>(base);
      setState(s);
      setScene((prev) => (prev && s.scenes.some((x) => x.ref === prev) ? prev : s.scenes[0]?.ref ?? ''));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [base]);

  useEffect(() => { void load(); }, [load]);

  async function run(fn: () => Promise<State>) {
    setBusy(true);
    setError(null);
    try { setState(await fn()); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const call = (path: string, method: string, body?: unknown) =>
    () => request<State>(`${base}${path}`, { method, body: body === undefined ? undefined : JSON.stringify(body) });

  if (!state) return <main style={{ padding: 16 }}>{error ? <p role="alert" style={{ color: 'crimson' }}>{error}</p> : 'Loading...'}</main>;

  const shots = state.shots.filter((s) => s.scene_ref === scene);
  const total = shots.reduce((sum, s) => sum + s.duration_seconds, 0);
  const approved = state.shots.filter((s) => s.status === 'approved').length;

  function move(shot: Shot, dir: -1 | 1) {
    const ids = shots.map((s) => s.id);
    const i = ids.indexOf(shot.id);
    const j = i + dir;
    if (j < 0 || j >= ids.length) return;
    [ids[i], ids[j]] = [ids[j], ids[i]];
    void run(call('/order', 'PUT', { scene_ref: scene, shot_ids: ids }));
  }

  return (
    <main className="page-shell" style={{ maxWidth: 1000, margin: '0 auto', padding: 16 }}>
      <h1>Shot list</h1>
      <datalist id="angles">{ANGLES.map((a) => <option key={a} value={a} />)}</datalist>
      <datalist id="moves">{MOVES.map((a) => <option key={a} value={a} />)}</datalist>
      {error && <p role="alert" style={{ color: 'crimson' }}>{error}</p>}
      <p>
        Based on the {state.source_label}. {approved} approved shots in total.{' '}
        <Link href={`/projects/${projectId}/storyboard`}>Go to storyboard</Link>
      </p>
      {!state.locked && <p>Lock the script on the Shooting Script page first, so scene numbers stay fixed while you plan shots.</p>}
      {state.scenes.length === 0 && <p>Your script has no scene headings yet.</p>}

      {state.scenes.length > 0 && (
        <>
          <div style={row}>
            <select value={scene} onChange={(e) => setScene(e.target.value)}>
              {state.scenes.map((s) => (
                <option key={s.ref} value={s.ref}>
                  {s.ref}. {s.heading} ({state.shots.filter((x) => x.scene_ref === s.ref).length} shots)
                </option>
              ))}
            </select>
            <button disabled={busy} onClick={() => run(call('/suggest', 'POST', { scene_ref: scene, replace: false }))}>
              Starter shots (rules, no AI)
            </button>
            <button disabled={busy} onClick={() => run(call('/suggest-ai', 'POST', { scene_ref: scene, replace: false }))}>
              AI-suggest shots
            </button>
            <button disabled={busy} onClick={() => run(call('/suggest-ai', 'POST', { scene_ref: scene, replace: true }))}>
              Redo untouched suggestions (AI)
            </button>
            <button disabled={busy} onClick={() => run(call('/shots', 'POST', { scene_ref: scene }))}>Add shot</button>
          </div>
          <p>Scene length estimate from these shots: about {total} seconds. Suggestions come from the script text and are only a starting point.</p>

          {shots.map((shot) => (
            <ShotCard
              key={shot.id}
              shot={shot}
              busy={busy}
              onSave={(patch) => run(call(`/shots/${shot.id}`, 'PATCH', patch))}
              onStatus={(status) => run(call(`/shots/${shot.id}`, 'PATCH', { status }))}
              onMove={(dir) => move(shot, dir)}
              onDelete={() => run(call(`/shots/${shot.id}`, 'DELETE'))}
            />
          ))}
          {shots.length === 0 && <p>No shots for this scene yet.</p>}
        </>
      )}

      {state.shots.some((s) => s.scene_missing) && (
        <div style={box}>
          <b>Shots whose scene is no longer in the script</b>
          <ul>
            {state.shots.filter((s) => s.scene_missing).map((s) => (
              <li key={s.id}>
                Scene {s.scene_ref}, shot {s.shot_number}: {s.shot_size}{' '}
                <button disabled={busy} onClick={() => run(call(`/shots/${s.id}`, 'DELETE'))}>Delete</button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </main>
  );
}
