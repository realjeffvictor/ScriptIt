'use client';

import Link from 'next/link';
import { useCallback, useEffect, useState } from 'react';
import type { CSSProperties } from 'react';
import { useParams } from 'next/navigation';

import { apiBaseUrl, request } from '@/lib/api';

type Img = { id: number; source: string; created_at: string | null };
type Frame = {
  id: number; shot_id: number | null; scene_ref: string; visual_description: string;
  character_positioning: string; camera_framing: string; environment: string; lighting: string;
  action: string; audio_ref: string; directors_note: string; status: string;
  selected_image_id: number | null; images: Img[];
};
type Board = {
  settings: { look: 'sketch' | 'color'; style_notes: string };
  image_status: { configured: boolean; missing_variable: string | null; model: string; daily_limit: number };
  ai_images_last_24h: number;
  frames: Frame[];
};
type Draft = Pick<Frame, 'visual_description' | 'character_positioning' | 'camera_framing' | 'environment' | 'lighting' | 'action' | 'audio_ref' | 'directors_note'>;

const box: CSSProperties = { border: '1px solid #8884', borderRadius: 8, padding: 12, marginBottom: 12 };
const row: CSSProperties = { display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', marginBottom: 8 };
const label: CSSProperties = { display: 'block', fontSize: 13, flex: '1 1 220px' };
const wide: CSSProperties = { display: 'block', width: '100%' };

function BlobImage({ path, alt, style }: { path: string; alt: string; style?: CSSProperties }) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    setUrl(null);
    setFailed(false);
    fetch(`${apiBaseUrl}${path}`, { credentials: 'include' })
      .then((response) => {
        if (!response.ok) throw new Error('missing');
        return response.blob();
      })
      .then((blob) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setUrl(objectUrl);
      })
      .catch(() => { if (active) setFailed(true); });
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [path]);
  if (failed) return <span>Image unavailable</span>;
  if (!url) return <span>Loading image...</span>;
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={url} alt={alt} style={style} />;
}

function FrameCard(props: {
  frame: Frame; index: number; base: string; busy: boolean; aiReady: boolean;
  onSave: (patch: Draft) => void; onStatus: (s: string) => void; onMove: (d: -1 | 1) => void;
  onDelete: () => void; onUpload: (file: File) => void; onGenerate: (count: number) => void;
  onSelect: (id: number) => void; onDeleteImage: (id: number) => void;
}) {
  const { frame, busy } = props;
  const [d, setD] = useState<Draft>({
    visual_description: frame.visual_description, character_positioning: frame.character_positioning,
    camera_framing: frame.camera_framing, environment: frame.environment, lighting: frame.lighting,
    action: frame.action, audio_ref: frame.audio_ref, directors_note: frame.directors_note,
  });
  const [count, setCount] = useState(1);
  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setD({ ...d, [key]: value });
  const approved = frame.status === 'approved';

  return (
    <div style={{ ...box, background: approved ? '#2e7d3222' : 'transparent' }}>
      <div style={row}>
        <b>Frame {props.index + 1}{frame.scene_ref ? `, scene ${frame.scene_ref}` : ''}</b>
        <span>[{frame.status}]</span>
        <button disabled={busy} onClick={() => props.onMove(-1)}>Up</button>
        <button disabled={busy} onClick={() => props.onMove(1)}>Down</button>
      </div>

      <div style={{ ...row, alignItems: 'flex-start' }}>
        <div style={{ flex: '1 1 380px', minHeight: 120, border: '1px dashed #8886', borderRadius: 6, padding: 6, textAlign: 'center' }}>
          {frame.selected_image_id
            ? <BlobImage path={`${props.base}/images/${frame.selected_image_id}`} alt={`Storyboard frame ${props.index + 1}`} style={{ maxWidth: '100%' }} />
            : <p>No image yet. Upload one or generate one.</p>}
        </div>
        <div style={{ flex: '1 1 260px' }}>
          <div style={row}>
            <label>
              Upload your own{' '}
              <input type="file" accept="image/png,image/jpeg,image/webp" disabled={busy}
                onChange={(e) => { const f = e.target.files?.[0]; if (f) props.onUpload(f); e.target.value = ''; }} />
            </label>
          </div>
          <div style={row}>
            <select value={count} onChange={(e) => setCount(Number(e.target.value))} disabled={!props.aiReady || busy}>
              <option value={1}>1 image</option><option value={2}>2 alternatives</option><option value={3}>3 alternatives</option>
            </select>
            <button disabled={busy || !props.aiReady} onClick={() => props.onGenerate(count)}>
              {frame.images.some((i) => i.source === 'ai') ? 'Generate more (AI)' : 'Generate with AI'}
            </button>
          </div>
          {!props.aiReady && <small>AI generation is not set up. Uploading still works.</small>}
          {busy && <p>Working... AI images can take up to a minute each.</p>}
        </div>
      </div>

      {frame.images.length > 1 && (
        <div style={row}>
          {frame.images.map((img) => (
            <div key={img.id} style={{ border: img.id === frame.selected_image_id ? '2px solid #2e7d32' : '1px solid #8884', padding: 4, borderRadius: 6, textAlign: 'center' }}>
              <BlobImage path={`${props.base}/images/${img.id}`} alt={`Option ${img.id}`} style={{ width: 120 }} />
              <div style={{ fontSize: 12 }}>{img.source === 'ai' ? 'AI' : 'Uploaded'}</div>
              <button disabled={busy || img.id === frame.selected_image_id} onClick={() => props.onSelect(img.id)}>Use</button>{' '}
              <button disabled={busy} onClick={() => { if (confirm('Delete this image?')) props.onDeleteImage(img.id); }}>Delete</button>
            </div>
          ))}
        </div>
      )}
      {frame.images.length === 1 && (
        <button disabled={busy} onClick={() => { if (confirm('Delete this image?')) props.onDeleteImage(frame.images[0].id); }}>Delete image</button>
      )}

      <div style={row}>
        <label style={label}>Visual description
          <textarea style={wide} rows={3} value={d.visual_description} onChange={(e) => set('visual_description', e.target.value)} />
        </label>
        <label style={label}>Character positioning
          <textarea style={wide} rows={3} value={d.character_positioning} onChange={(e) => set('character_positioning', e.target.value)} />
        </label>
      </div>
      <div style={row}>
        <label style={label}>Camera framing
          <input style={wide} value={d.camera_framing} onChange={(e) => set('camera_framing', e.target.value)} />
        </label>
        <label style={label}>Environment
          <input style={wide} value={d.environment} onChange={(e) => set('environment', e.target.value)} />
        </label>
        <label style={label}>Lighting direction
          <input style={wide} value={d.lighting} onChange={(e) => set('lighting', e.target.value)} />
        </label>
      </div>
      <div style={row}>
        <label style={label}>Action
          <textarea style={wide} rows={2} value={d.action} onChange={(e) => set('action', e.target.value)} />
        </label>
        <label style={label}>Dialogue or audio reference
          <textarea style={wide} rows={2} value={d.audio_ref} onChange={(e) => set('audio_ref', e.target.value)} />
        </label>
        <label style={label}>Director&apos;s note
          <textarea style={wide} rows={2} value={d.directors_note} onChange={(e) => set('directors_note', e.target.value)} />
        </label>
      </div>
      <div style={row}>
        <button disabled={busy} onClick={() => props.onSave(d)}>Save</button>
        <button disabled={busy} onClick={() => props.onStatus(approved ? 'draft' : 'approved')}>{approved ? 'Unapprove' : 'Approve frame'}</button>
        <button disabled={busy} onClick={() => { if (confirm('Delete this frame and its images?')) props.onDelete(); }}>Delete frame</button>
      </div>
    </div>
  );
}

export default function StoryboardPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const base = `/projects/${projectId}/storyboard`;
  const [board, setBoard] = useState<Board | null>(null);
  const [look, setLook] = useState<'sketch' | 'color'>('sketch');
  const [notes, setNotes] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busyFrame, setBusyFrame] = useState<number | null>(null);
  const [busyAll, setBusyAll] = useState(false);

  const apply = useCallback((b: Board) => {
    setBoard(b);
    setLook(b.settings.look);
    setNotes(b.settings.style_notes);
  }, []);

  const load = useCallback(async () => {
    try {
      apply(await request<Board>(base));
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [base, apply]);

  useEffect(() => { void load(); }, [load]);

  async function run(fn: () => Promise<Board & { error?: string | null }>, frameId: number | null = null) {
    setError(null);
    setMessage(null);
    if (frameId === null) setBusyAll(true); else setBusyFrame(frameId);
    try {
      const result = await fn();
      apply(result);
      if (result.error) setError(`Some images were not made: ${result.error}`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusyAll(false);
      setBusyFrame(null);
    }
  }

  const call = (path: string, method: string, body?: unknown) =>
    () => request<Board>(`${base}${path}`, { method, body: body === undefined ? undefined : JSON.stringify(body) });

  async function upload(frameId: number, file: File) {
    await run(async () => {
      const form = new FormData();
      form.append('file', file);
      const response = await fetch(`${apiBaseUrl}${base}/frames/${frameId}/upload`, {
        method: 'POST', body: form, credentials: 'include',
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof body?.detail === 'string' ? body.detail : 'Upload failed.');
      return body as Board;
    }, frameId);
  }

  function move(index: number, dir: -1 | 1) {
    if (!board) return;
    const ids = board.frames.map((f) => f.id);
    const j = index + dir;
    if (j < 0 || j >= ids.length) return;
    [ids[index], ids[j]] = [ids[j], ids[index]];
    void run(call('/order', 'PUT', { frame_ids: ids }));
  }

  if (!board) return <main style={{ padding: 16 }}>{error ? <p role="alert" style={{ color: 'crimson' }}>{error}</p> : 'Loading...'}</main>;

  const aiReady = board.image_status.configured;
  const imagePath = base;

  return (
    <main className="page-shell" style={{ maxWidth: 1000, margin: '0 auto', padding: 16 }}>
      <h1>Storyboard</h1>
      {error && <p role="alert" style={{ color: 'crimson' }}>{error}</p>}
      {message && <p>{message}</p>}
      <p>
        Build frames from your approved shots, then give each one an image by uploading your own or generating one with AI.{' '}
        <Link href={`/projects/${projectId}/shot-list`}>Back to shot list</Link>
      </p>

      <section style={box}>
        <h2>Look and continuity</h2>
        <div style={row}>
          <label>Style{' '}
            <select value={look} onChange={(e) => setLook(e.target.value as 'sketch' | 'color')}>
              <option value="sketch">Black and white pencil sketch</option>
              <option value="color">Colour concept frame</option>
            </select>
          </label>
        </div>
        <label style={{ display: 'block' }}>
          Look notes for AI frames: describe each main character (age, build, hair, clothing), key locations and props, the same way every time.
          <textarea style={wide} rows={4} value={notes} onChange={(e) => setNotes(e.target.value)} />
        </label>
        <button disabled={busyAll} style={{ marginTop: 8 }}
          onClick={() => run(call('/settings', 'PATCH', { look, style_notes: notes }))}>Save look notes</button>
        <p style={{ opacity: 0.8 }}>
          {aiReady
            ? `AI generation is on (model: ${board.image_status.model}). It costs money for every image, so start with one image per frame. Used in the last 24 hours: ${board.ai_images_last_24h} of ${board.image_status.daily_limit}. AI cannot promise the same face in every frame; clear look notes help but are not a guarantee.`
            : `AI generation is off: set ${board.image_status.missing_variable ?? 'IMAGE_API_KEY'} in backend/.env.images and restart the API. Uploading your own images works without it.`}
        </p>
      </section>

      <div style={row}>
        <button disabled={busyAll}
          onClick={() => run(call('/frames/from-approved-shots', 'POST'))}>Create frames from approved shots</button>
        <button disabled={busyAll} onClick={() => run(call('/frames', 'POST', {}))}>Add blank frame</button>
      </div>

      {board.frames.length === 0 && <p>No frames yet. Approve some shots in the Shot List, then create frames from them.</p>}
      {board.frames.map((frame, index) => (
        <FrameCard
          key={frame.id}
          frame={frame}
          index={index}
          base={imagePath}
          busy={busyAll || busyFrame === frame.id}
          aiReady={aiReady}
          onSave={(patch) => run(call(`/frames/${frame.id}`, 'PATCH', patch), frame.id)}
          onStatus={(status) => run(call(`/frames/${frame.id}`, 'PATCH', { status }), frame.id)}
          onMove={(dir) => move(index, dir)}
          onDelete={() => run(call(`/frames/${frame.id}`, 'DELETE'), frame.id)}
          onUpload={(file) => upload(frame.id, file)}
          onGenerate={(count) => run(call(`/frames/${frame.id}/generate`, 'POST', { count }), frame.id)}
          onSelect={(id) => run(call(`/frames/${frame.id}/images/${id}/select`, 'POST'), frame.id)}
          onDeleteImage={(id) => run(call(`/frames/${frame.id}/images/${id}`, 'DELETE'), frame.id)}
        />
      ))}
    </main>
  );
}
