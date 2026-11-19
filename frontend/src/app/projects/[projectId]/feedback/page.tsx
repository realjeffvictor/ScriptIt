'use client';

import { useCallback, useEffect, useState } from 'react';
import type { CSSProperties } from 'react';
import { useParams } from 'next/navigation';

import { request } from '@/lib/api';

type Version = { id: number; label: string; created_at: string };
type Invitation = { id: number; email?: string; status?: string; reviewer_name?: string | null };
type Comment = {
  id: number;
  text?: string;
  category?: string;
  status?: string;
  reviewer?: string | null;
  element_id?: string | null;
  quoted_text?: string;
  suggested_replacement?: string | null;
  owner_reply?: string | null;
};
type Assessment = {
  reviewer?: string | null;
  ratings?: Record<string, number>;
  strengths?: string;
  weaknesses?: string;
  confusion?: string;
  recommendation?: string;
};
type FeedbackData = { comments: Comment[]; assessments: Assessment[] };

const box: CSSProperties = { border: '1px solid #8884', borderRadius: 8, padding: 12, marginBottom: 12 };
const row: CSSProperties = { display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', marginBottom: 8 };

function findUrls(value: unknown, found: string[] = []): string[] {
  if (typeof value === 'string' && /^https?:\/\//.test(value)) found.push(value);
  else if (Array.isArray(value)) value.forEach((item) => findUrls(item, found));
  else if (value && typeof value === 'object') Object.values(value).forEach((item) => findUrls(item, found));
  return found;
}

export default function FeedbackPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const base = `/projects/${projectId}/feedback`;
  const [versions, setVersions] = useState<Version[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [feedback, setFeedback] = useState<FeedbackData>({ comments: [], assessments: [] });
  const [analysis, setAnalysis] = useState<Record<string, unknown> | null>(null);
  const [useAi, setUseAi] = useState(false);
  const [edits, setEdits] = useState<Record<number, number>>({});
  const [replies, setReplies] = useState<Record<number, string>>({});
  const [form, setForm] = useState({ email: '', version_id: '', message: '', allow_pdf: false, require_account: false });
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [v, i, f] = await Promise.all([
        request<Version[]>(`/projects/${projectId}/screenplay/versions`),
        request<Invitation[]>(`${base}/invitations`),
        request<FeedbackData>(base),
      ]);
      setVersions(v.map((x) => ({ id: x.id, label: x.label, created_at: x.created_at })));
      setInvitations(Array.isArray(i) ? i : []);
      setFeedback(f);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [base, projectId]);

  useEffect(() => { void load(); }, [load]);

  async function act(fn: () => Promise<unknown>, success?: string) {
    setError(null);
    setMessage(null);
    try {
      await fn();
      if (success) setMessage(success);
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function invite() {
    setError(null);
    setMessage(null);
    try {
      const result = await request<unknown>(`${base}/invitations`, {
        method: 'POST',
        body: JSON.stringify({
          email: form.email,
          version_id: Number(form.version_id),
          message: form.message,
          allow_pdf: form.allow_pdf,
          require_account: form.require_account,
        }),
      });
      const links = findUrls(result);
      setMessage(
        links.length
          ? `Invitation created. If no email arrives, send this link yourself: ${links.join(' ')}`
          : 'Invitation created.',
      );
      setForm({ ...form, email: '', message: '' });
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function proposeEdit(c: Comment) {
    setError(null);
    try {
      const created = await request<{ id?: number }>(`${base}/comments/${c.id}/proposed-edits`, {
        method: 'POST',
        body: JSON.stringify({
          element_id: c.element_id,
          original_text: c.quoted_text,
          replacement_text: c.suggested_replacement,
        }),
      });
      if (typeof created?.id === 'number') setEdits({ ...edits, [c.id]: created.id });
      setMessage('Proposed edit created. Nothing changes in the script until you approve it.');
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const decideEdit = (commentId: number, action: 'approve' | 'dismiss') => {
    const editId = edits[commentId];
    if (!editId) return;
    void act(
      () => request(`${base}/proposed-edits/${editId}`, { method: 'POST', body: JSON.stringify({ action }) }),
      action === 'approve' ? 'Edit approved.' : 'Edit dismissed.',
    );
    const next = { ...edits };
    delete next[commentId];
    setEdits(next);
  };

  return (
    <main className="page-shell" style={{ maxWidth: 1000, margin: '0 auto', padding: 16 }}>
      <h1>Feedback and script review</h1>
      {error && <p role="alert" style={{ color: 'crimson' }}>{error}</p>}
      {message && <p>{message}</p>}

      <section style={box}>
        <h2>Invite a reviewer</h2>
        <p>Reviewers can read the chosen version and add comments. They cannot edit your script.</p>
        <div style={row}>
          <input type="email" placeholder="Reviewer email" value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <select value={form.version_id} onChange={(e) => setForm({ ...form, version_id: e.target.value })}>
            <option value="">Script version...</option>
            {versions.map((v) => (
              <option key={v.id} value={v.id}>{v.label} ({new Date(v.created_at).toLocaleDateString()})</option>
            ))}
          </select>
          <label><input type="checkbox" checked={form.allow_pdf}
            onChange={(e) => setForm({ ...form, allow_pdf: e.target.checked })} /> Allow PDF</label>
          <label><input type="checkbox" checked={form.require_account}
            onChange={(e) => setForm({ ...form, require_account: e.target.checked })} /> Require account</label>
        </div>
        <textarea style={{ width: '100%' }} rows={2} placeholder="Personal message (optional)" value={form.message}
          onChange={(e) => setForm({ ...form, message: e.target.value })} />
        <button style={{ marginTop: 8 }} onClick={invite} disabled={!form.email.includes('@') || !form.version_id}>
          Send invitation
        </button>
        {versions.length === 0 && <p>Save a version in the Screenplay editor first, so there is something to share.</p>}
      </section>

      <section style={box}>
        <h2>Invitations</h2>
        {invitations.length === 0 && <p>None yet.</p>}
        <ul>
          {invitations.map((inv) => (
            <li key={inv.id}>
              {inv.email} {inv.reviewer_name ? `(${inv.reviewer_name})` : ''}: {inv.status}{' '}
              {inv.status !== 'revoked' && (
                <button onClick={() => act(() => request(`${base}/invitations/${inv.id}`, { method: 'PATCH', body: JSON.stringify({ status: 'revoked' }) }), 'Access revoked.')}>
                  Revoke
                </button>
              )}
            </li>
          ))}
        </ul>
      </section>

      <section style={box}>
        <h2>Assessments</h2>
        {feedback.assessments.length === 0 && <p>No submitted assessments yet.</p>}
        {feedback.assessments.map((a, index) => (
          <div key={index} style={{ marginBottom: 12 }}>
            <b>{a.reviewer ?? 'Reviewer'}</b>: {a.recommendation}
            <div>
              {a.ratings && Object.entries(a.ratings).map(([k, v]) => <span key={k} style={{ marginRight: 12 }}>{k}: {v}/5</span>)}
            </div>
            {a.strengths && <p><b>Strengths:</b> {a.strengths}</p>}
            {a.weaknesses && <p><b>Weaknesses:</b> {a.weaknesses}</p>}
            {a.confusion && <p><b>Confusing:</b> {a.confusion}</p>}
          </div>
        ))}
      </section>

      <section style={box}>
        <h2>Comments</h2>
        {feedback.comments.length === 0 && <p>No comments yet.</p>}
        {feedback.comments.map((c) => (
          <div key={c.id} style={{ ...box, background: '#8881' }}>
            <p><b>{c.reviewer ?? 'Reviewer'}</b> ({c.category}) [{c.status}]</p>
            {c.quoted_text && <blockquote style={{ margin: '4px 0', opacity: 0.8 }}>{c.quoted_text}</blockquote>}
            <p>{c.text}</p>
            {c.suggested_replacement && <p><b>Suggested replacement:</b> {c.suggested_replacement}</p>}
            {c.owner_reply && <p><b>Your reply:</b> {c.owner_reply}</p>}
            <div style={row}>
              <button onClick={() => act(() => request(`${base}/comments/${c.id}`, { method: 'PATCH', body: JSON.stringify({ status: 'accepted-as-note' }) }))}>Accept as note</button>
              <button onClick={() => act(() => request(`${base}/comments/${c.id}`, { method: 'PATCH', body: JSON.stringify({ status: 'resolved' }) }))}>Resolve</button>
              <button onClick={() => act(() => request(`${base}/comments/${c.id}`, { method: 'PATCH', body: JSON.stringify({ status: 'dismissed' }) }))}>Dismiss</button>
              <button onClick={() => act(() => request(`${base}/comments/${c.id}/tasks`, { method: 'POST' }), 'Rewrite task created.')}>Make rewrite task</button>
              {c.element_id && c.quoted_text && c.suggested_replacement && !edits[c.id] && (
                <button onClick={() => proposeEdit(c)}>Propose edit</button>
              )}
              {edits[c.id] && (
                <>
                  <button onClick={() => decideEdit(c.id, 'approve')}>Approve edit</button>
                  <button onClick={() => decideEdit(c.id, 'dismiss')}>Dismiss edit</button>
                </>
              )}
            </div>
            <div style={row}>
              <input style={{ flex: 1, minWidth: 220 }} placeholder="Reply (not shown to the reviewer)" value={replies[c.id] ?? ''}
                onChange={(e) => setReplies({ ...replies, [c.id]: e.target.value })} />
              <button disabled={!(replies[c.id] ?? '').trim()}
                onClick={() => act(() => request(`${base}/comments/${c.id}`, { method: 'PATCH', body: JSON.stringify({ owner_reply: replies[c.id], reply_visible: false }) }), 'Reply saved.')}>
                Save reply
              </button>
            </div>
          </div>
        ))}
      </section>

      <section style={box}>
        <h2>Analyse feedback</h2>
        <p>Finds repeated concerns and conflicting opinions. It never changes your script.</p>
        <div style={row}>
          <label><input type="checkbox" checked={useAi} onChange={(e) => setUseAi(e.target.checked)} /> Use AI</label>
          <button onClick={async () => {
            setError(null);
            try { setAnalysis(await request<Record<string, unknown>>(`${base}/analyse`, { method: 'POST', body: JSON.stringify({ use_ai: useAi }) })); }
            catch (e) { setError((e as Error).message); }
          }}>Run analysis</button>
        </div>
        {analysis && Object.entries(analysis).map(([key, value]) => (
          <div key={key}>
            <h3>{key.replace(/_/g, ' ')}</h3>
            <pre style={{ whiteSpace: 'pre-wrap' }}>{typeof value === 'string' ? value : JSON.stringify(value, null, 2)}</pre>
          </div>
        ))}
      </section>
    </main>
  );
}
