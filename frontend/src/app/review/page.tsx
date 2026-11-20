'use client';

import { Suspense, useCallback, useEffect, useState } from 'react';
import type { CSSProperties } from 'react';
import { useSearchParams } from 'next/navigation';

import { request } from '@/lib/api';

type El = { id: string; type: string; text: string };
type Session = {
  project_title: string;
  reviewer_name: string;
  version: { label: string; elements: El[] };
  documents: unknown;
  allow_pdf: boolean;
  submitted: boolean;
};
type Comment = {
  id: number;
  parent_id: number | null;
  element_id: string | null;
  quoted_text: string;
  text: string;
  category: string;
  suggested_replacement: string | null;
  status: string;
  owner_reply: string | null;
};

const CATEGORIES = ['general', 'scene', 'character', 'dialogue', 'story-structure', 'pacing', 'continuity', 'production'];
const RATING_KEYS = ['story', 'structure', 'characters', 'dialogue', 'pacing', 'originality', 'production_potential'];
const RECOMMENDATIONS = ['Not ready', 'Needs work', 'Promising', 'Ready'];

const box: CSSProperties = { border: '1px solid #8884', borderRadius: 8, padding: 12, marginBottom: 12 };
const row: CSSProperties = { display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', marginBottom: 8 };

function elementStyle(type: string): CSSProperties {
  const base: CSSProperties = { margin: '0 0 10px', whiteSpace: 'pre-wrap', fontFamily: 'Courier New, monospace', fontSize: 15 };
  switch (type) {
    case 'scene_heading': return { ...base, fontWeight: 700, textTransform: 'uppercase', marginTop: 20 };
    case 'character': return { ...base, marginLeft: '38%', marginBottom: 0, textTransform: 'uppercase' };
    case 'parenthetical': return { ...base, marginLeft: '30%', marginBottom: 0 };
    case 'dialogue': return { ...base, marginLeft: '20%', marginRight: '15%' };
    case 'transition': return { ...base, textAlign: 'right', textTransform: 'uppercase' };
    case 'centered_text': return { ...base, textAlign: 'center' };
    default: return base;
  }
}

function DocumentsView({ value }: { value: unknown }) {
  if (!value || typeof value !== 'object' || Object.keys(value).length === 0) return null;
  return (
    <section style={box}>
      <h2>Supporting documents</h2>
      {Object.entries(value as Record<string, unknown>).map(([key, doc]) => (
        <details key={key} style={{ marginBottom: 8 }}>
          <summary>{key.replace(/[_-]/g, ' ')}</summary>
          <pre style={{ whiteSpace: 'pre-wrap' }}>{typeof doc === 'string' ? doc : JSON.stringify(doc, null, 2)}</pre>
        </details>
      ))}
    </section>
  );
}

function ReviewInner() {
  const token = useSearchParams().get('token');
  const [phase, setPhase] = useState<'loading' | 'accept' | 'review' | 'none' | 'declined'>('loading');
  const [session, setSession] = useState<Session | null>(null);
  const [comments, setComments] = useState<Comment[]>([]);
  const [name, setName] = useState('');
  const [selected, setSelected] = useState<El | null>(null);
  const [form, setForm] = useState({ category: 'general', text: '', replacement: '' });
  const [ratings, setRatings] = useState<Record<string, number>>({});
  const [assess, setAssess] = useState({ strengths: '', weaknesses: '', confusion: '', recommendation: 'Needs work' });
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const loadSession = useCallback(async () => {
    try {
      const s = await request<Session>('/review/session');
      setSession(s);
      setComments(await request<Comment[]>('/review/comments'));
      try {
        const a = await request<Record<string, unknown>>('/review/assessment');
        if (a && typeof a === 'object') {
          if (a.ratings && typeof a.ratings === 'object') setRatings(a.ratings as Record<string, number>);
          setAssess((prev) => ({
            strengths: typeof a.strengths === 'string' ? a.strengths : prev.strengths,
            weaknesses: typeof a.weaknesses === 'string' ? a.weaknesses : prev.weaknesses,
            confusion: typeof a.confusion === 'string' ? a.confusion : prev.confusion,
            recommendation: typeof a.recommendation === 'string' ? a.recommendation : prev.recommendation,
          }));
        }
      } catch { /* no saved assessment yet */ }
      setPhase('review');
    } catch {
      setPhase(token ? 'accept' : 'none');
    }
  }, [token]);

  useEffect(() => { void loadSession(); }, [loadSession]);

  async function respond(decision: 'accept' | 'decline') {
    setError(null);
    try {
      await request('/review/respond', { method: 'POST', body: JSON.stringify({ token, name: name.trim(), decision }) });
      if (decision === 'decline') { setPhase('declined'); return; }
      await loadSession();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function addComment() {
    setError(null);
    setMessage(null);
    try {
      await request('/review/comments', {
        method: 'POST',
        body: JSON.stringify({
          text: form.text,
          category: form.category,
          element_id: selected?.id ?? null,
          quoted_text: selected?.text ?? '',
          suggested_replacement: form.replacement.trim() || null,
        }),
      });
      setForm({ ...form, text: '', replacement: '' });
      setSelected(null);
      setComments(await request<Comment[]>('/review/comments'));
      setMessage('Comment added.');
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function saveAssessment(submit: boolean) {
    setError(null);
    setMessage(null);
    if (submit && !confirm('Submit your assessment? You will not be able to change it afterwards.')) return;
    try {
      await request('/review/assessment', { method: 'PUT', body: JSON.stringify({ ratings, ...assess, submit }) });
      setMessage(submit ? 'Assessment submitted. Thank you.' : 'Draft saved.');
      if (submit) await loadSession();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  if (phase === 'loading') return <p style={{ padding: 16 }}>Loading...</p>;
  if (phase === 'none') return <main style={{ padding: 16 }}><p>This review link is missing or no longer valid. Please use the link from your invitation email.</p></main>;
  if (phase === 'declined') return <main style={{ padding: 16 }}><p>You declined this invitation. You can close this page.</p></main>;

  if (phase === 'accept') {
    return (
      <main style={{ maxWidth: 520, margin: '40px auto', padding: 16 }}>
        <h1>Script review invitation</h1>
        <p>You have been invited to read a screenplay and give feedback. You can comment, but you cannot edit the script.</p>
        {error && <p role="alert" style={{ color: 'crimson' }}>{error}</p>}
        <label style={{ display: 'block', marginBottom: 8 }}>
          Your name
          <input style={{ display: 'block', width: '100%' }} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <div style={row}>
          <button onClick={() => respond('accept')} disabled={!name.trim()}>Accept and start reading</button>
          <button onClick={() => respond('decline')}>Decline</button>
        </div>
      </main>
    );
  }

  if (!session) return null;
  const topLevel = comments.filter((c) => c.parent_id === null);

  return (
    <main style={{ maxWidth: 900, margin: '0 auto', padding: 16 }}>
      <h1>{session.project_title}</h1>
      <p>Reading version: {session.version.label} | Reviewer: {session.reviewer_name}</p>
      {error && <p role="alert" style={{ color: 'crimson' }}>{error}</p>}
      {message && <p>{message}</p>}

      <DocumentsView value={session.documents} />

      <section style={{ ...box, background: '#fffdf6', color: '#111' }}>
        <p style={{ fontFamily: 'sans-serif', fontSize: 13, opacity: 0.7 }}>Click any line to comment on it.</p>
        {session.version.elements.map((el) => (
          <p key={el.id} onClick={() => setSelected(el)}
            style={{ ...elementStyle(el.type), cursor: 'pointer', background: selected?.id === el.id ? '#ffe9a8' : undefined }}>
            {el.text}
          </p>
        ))}
      </section>

      <section style={box}>
        <h2>Add a comment</h2>
        <p>{selected ? <>On: <i>{selected.text.slice(0, 120)}</i></> : 'General comment (click a line above to attach it to that line).'}</p>
        <div style={row}>
          <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
            {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
          </select>
          {selected && <button onClick={() => setSelected(null)}>Clear line</button>}
        </div>
        <textarea style={{ width: '100%' }} rows={3} placeholder="What did you notice?" value={form.text}
          onChange={(e) => setForm({ ...form, text: e.target.value })} />
        {selected && (
          <textarea style={{ width: '100%', marginTop: 8 }} rows={2} placeholder="Suggested replacement for this line (optional)"
            value={form.replacement} onChange={(e) => setForm({ ...form, replacement: e.target.value })} />
        )}
        <button style={{ marginTop: 8 }} onClick={addComment} disabled={!form.text.trim()}>Add comment</button>
      </section>

      <section style={box}>
        <h2>Your comments</h2>
        {topLevel.length === 0 && <p>None yet.</p>}
        {topLevel.map((c) => (
          <div key={c.id} style={{ marginBottom: 10 }}>
            <b>{c.category}</b> {c.quoted_text && <i>on "{c.quoted_text.slice(0, 80)}"</i>}
            <div>{c.text}</div>
            {c.suggested_replacement && <div>Suggested: {c.suggested_replacement}</div>}
            {c.owner_reply && <div><b>Writer replied:</b> {c.owner_reply}</div>}
          </div>
        ))}
      </section>

      <section style={box}>
        <h2>Overall assessment</h2>
        {session.submitted ? <p>You have submitted your assessment. Thank you.</p> : (
          <>
            <div style={row}>
              {RATING_KEYS.map((key) => (
                <label key={key}>{key.replace('_', ' ')}{' '}
                  <select value={ratings[key] ?? ''} onChange={(e) => setRatings({ ...ratings, [key]: Number(e.target.value) })}>
                    <option value="">-</option>
                    {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
                  </select>
                </label>
              ))}
            </div>
            {(['strengths', 'weaknesses', 'confusion'] as const).map((key) => (
              <label key={key} style={{ display: 'block', marginBottom: 8 }}>
                {key === 'confusion' ? 'What confused you?' : key[0].toUpperCase() + key.slice(1)}
                <textarea style={{ display: 'block', width: '100%' }} rows={3} value={assess[key]}
                  onChange={(e) => setAssess({ ...assess, [key]: e.target.value })} />
              </label>
            ))}
            <label>Recommendation{' '}
              <select value={assess.recommendation} onChange={(e) => setAssess({ ...assess, recommendation: e.target.value })}>
                {RECOMMENDATIONS.map((r) => <option key={r}>{r}</option>)}
              </select>
            </label>
            <div style={{ ...row, marginTop: 8 }}>
              <button onClick={() => saveAssessment(false)}>Save draft</button>
              <button onClick={() => saveAssessment(true)}>Submit assessment</button>
            </div>
          </>
        )}
      </section>
    </main>
  );
}

export default function ReviewPage() {
  return <Suspense fallback={<p style={{ padding: 16 }}>Loading...</p>}><ReviewInner /></Suspense>;
}
