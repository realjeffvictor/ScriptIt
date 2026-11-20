'use client';

import { useCallback, useEffect, useState } from 'react';
import type { CSSProperties } from 'react';
import { useParams } from 'next/navigation';

import { apiBaseUrl, request } from '@/lib/api';

type Doc = { document_type: string; content: string; status: string; verified_comps: Record<string, string>[] };
type Slide = { type: string; title: string; body: string };
type Letter = {
  id: number; letter_type: string; recipient_name: string; company: string;
  personalization: string; content: string; status: string; tracking_notes: string;
};
type Pack = {
  plan: string;
  documents: Doc[];
  deck: { template: string; slides: Slide[] };
  query_letters: Letter[];
  protection: Record<string, boolean>;
  protection_descriptions: Record<string, string>;
};
type Section = 'plan' | 'documents' | 'deck' | 'letters' | 'protect' | 'export';

const DOCS: [string, string][] = [
  ['logline', 'Logline'], ['short-synopsis', 'Short synopsis'], ['one-page-synopsis', 'One-page synopsis'],
  ['extended-synopsis', 'Extended synopsis'], ['treatment', 'Treatment'], ['writer-statement', "Writer's statement"],
  ['director-statement', "Director's statement"], ['project-overview', 'Project overview'],
  ['audience-market', 'Audience and market'], ['comparable-films', 'Comparable films'],
  ['production-potential', 'Production potential'], ['festival-strategy', 'Festival strategy notes'],
];
const SLIDE_TYPES = [
  'Title', 'Logline', 'Story Premise', 'Synopsis', 'Main Characters', 'Themes', 'Visual Direction and Tone',
  'Genre and Audience', 'Comparable Films', 'Production Vision', 'Writer Bio and Contact', 'Custom',
];
const QUERY_TYPES = [
  'literary-manager', 'agent', 'producer', 'production-company', 'studio', 'development-organisation', 'festival-or-fund',
];
const LETTER_STATUS = ['Draft', 'Sent', 'Replied', 'Passed', 'Requested script'];

const box: CSSProperties = { border: '1px solid #8884', borderRadius: 8, padding: 12, marginBottom: 12 };
const row: CSSProperties = { display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', marginBottom: 8 };

function candidates(result: unknown): string[] {
  const r = result as Record<string, unknown> | null;
  const list = r && (r.options ?? r.alternatives ?? r.suggestions ?? r.variants);
  if (Array.isArray(list)) {
    return list.map((item) => {
      if (typeof item === 'string') return item;
      const o = item as Record<string, unknown>;
      return String(o.content ?? o.text ?? o.draft ?? o.body ?? JSON.stringify(item));
    });
  }
  return r ? [JSON.stringify(r, null, 2)] : [];
}

export default function PackagingPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const base = `/projects/${projectId}/packaging`;
  const [data, setData] = useState<Pack | null>(null);
  const [section, setSection] = useState<Section>('documents');
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const [docType, setDocType] = useState('logline');
  const [draft, setDraft] = useState('');
  const [docStatus, setDocStatus] = useState('draft');
  const [verified, setVerified] = useState('');
  const [options, setOptions] = useState<string[]>([]);

  const [slides, setSlides] = useState<Slide[]>([]);
  const [template, setTemplate] = useState('dark-cinematic');

  const [letter, setLetter] = useState({ letter_type: 'producer', recipient_name: '', company: '', personalization: '', content: '' });
  const [letterOptions, setLetterOptions] = useState<string[]>([]);

  const [versions, setVersions] = useState<{ id: number; label: string }[]>([]);
  const [pack, setPack] = useState<{ selection: string[]; version: string; watermark: string }>({ selection: [], version: '', watermark: '' });

  const load = useCallback(async () => {
    try {
      const d = await request<Pack>(base);
      setData(d);
      setTemplate(d.deck.template);
      setSlides(d.deck.slides);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [base]);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    request<{ id: number; label: string }[]>(`/projects/${projectId}/screenplay/versions`)
      .then((v) => setVersions(v.map((x) => ({ id: x.id, label: x.label })))).catch(() => undefined);
  }, [projectId]);
  useEffect(() => {
    const current = data?.documents.find((d) => d.document_type === docType);
    setDraft(current?.content ?? '');
    setDocStatus(current?.status ?? 'draft');
    setOptions([]);
  }, [data, docType]);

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

  async function download(path: string, filename: string, init?: RequestInit) {
    setError(null);
    try {
      const response = await fetch(`${apiBaseUrl}${path}`, {
        credentials: 'include',
        ...init,
        headers: init?.body ? { 'Content-Type': 'application/json' } : undefined,
      });
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(typeof body?.detail === 'string' ? body.detail : `Download failed (${response.status}).`);
      }
      if ((response.headers.get('content-type') ?? '').includes('application/json')) {
        setMessage(JSON.stringify(await response.json(), null, 2));
        return;
      }
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      link.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const currentDoc = data?.documents.find((d) => d.document_type === docType);
  const patchLetter = (l: Letter, changes: Partial<Letter>) => {
    const { id, ...rest } = { ...l, ...changes };
    void act(() => request(`${base}/query-letters/${id}`, { method: 'PATCH', body: JSON.stringify(rest) }));
  };
  const moveSlide = (i: number, dir: -1 | 1) => {
    const j = i + dir;
    if (j < 0 || j >= slides.length) return;
    const next = [...slides];
    [next[i], next[j]] = [next[j], next[i]];
    setSlides(next);
  };

  return (
    <main className="page-shell" style={{ maxWidth: 1000, margin: '0 auto', padding: 16 }}>
      <h1>Packaging and selling</h1>
      {error && <p role="alert" style={{ color: 'crimson' }}>{error}</p>}
      {message && <pre style={{ whiteSpace: 'pre-wrap' }}>{message}</pre>}
      <div style={row}>
        {([['plan', 'Plan'], ['documents', 'Pitch documents'], ['deck', 'Pitch deck'], ['letters', 'Query letters'], ['protect', 'Protect your work'], ['export', 'Export package']] as [Section, string][]).map(([key, label]) => (
          <button key={key} onClick={() => setSection(key)} disabled={section === key}>{label}</button>
        ))}
      </div>

      {data && section === 'plan' && (
        <section style={box}>
          <h2>What is your plan for this project?</h2>
          <div style={row}>
            {([['pitch', 'Pitch to others'], ['produce', 'Produce it myself'], ['both', 'Both']] as [string, string][]).map(([key, label]) => (
              <button key={key} disabled={data.plan === key}
                onClick={() => act(() => request(`${base}/plan`, { method: 'PUT', body: JSON.stringify({ plan: key }) }), 'Plan saved.')}>
                {label}
              </button>
            ))}
          </div>
          <p>Current plan: <b>{data.plan}</b>. The tools below stay available whichever you choose.</p>
        </section>
      )}

      {data && section === 'documents' && (
        <section style={box}>
          <div style={row}>
            <select value={docType} onChange={(e) => setDocType(e.target.value)}>
              {DOCS.map(([key, label]) => <option key={key} value={key}>{label}{data.documents.some((d) => d.document_type === key) ? ' *' : ''}</option>)}
            </select>
            <select value={docStatus} onChange={(e) => setDocStatus(e.target.value)}>
              <option value="draft">draft</option><option value="final">final</option>
            </select>
            {currentDoc && <span>Saved versions: {(currentDoc as unknown as { versions: unknown[] }).versions?.length ?? 0}</span>}
          </div>
          <textarea style={{ width: '100%' }} rows={14} value={draft} onChange={(e) => setDraft(e.target.value)} />
          <div style={row}>
            <button onClick={() => act(() => request(`${base}/documents/${docType}`, {
              method: 'PUT',
              body: JSON.stringify({ content: draft, status: docStatus, verified_comps: currentDoc?.verified_comps ?? [] }),
            }), 'Saved as a new version.')}>Save</button>
            <button onClick={() => download(`${base}/documents/${docType}/pdf`, `${docType}.pdf`)} disabled={!currentDoc}>Download PDF</button>
          </div>
          {docType === 'comparable-films' && (
            <label style={{ display: 'block' }}>
              Comparable films you have verified yourself (one per line)
              <textarea style={{ display: 'block', width: '100%' }} rows={3} value={verified} onChange={(e) => setVerified(e.target.value)} />
            </label>
          )}
          <hr />
          <p>AI can propose alternatives. Check every fact before using it: titles, figures, awards and credits are never guaranteed to be correct.</p>
          <button onClick={async () => {
            setError(null);
            try {
              const result = await request<unknown>(`${base}/suggest`, {
                method: 'POST',
                body: JSON.stringify({ document_type: docType, verified_comps: verified.split('\n').map((x) => x.trim()).filter(Boolean) }),
              });
              setOptions(candidates(result));
            } catch (e) { setError((e as Error).message); }
          }}>Suggest alternatives</button>
          {options.map((text, i) => (
            <div key={i} style={{ ...box, marginTop: 8 }}>
              <pre style={{ whiteSpace: 'pre-wrap' }}>{text}</pre>
              <button onClick={() => setDraft(text)}>Use this in the editor</button>
            </div>
          ))}
        </section>
      )}

      {data && section === 'deck' && (
        <section style={box}>
          <div style={row}>
            <select value={template} onChange={(e) => setTemplate(e.target.value)}>
              <option>dark-cinematic</option><option>light-minimal</option><option>warm-paper</option>
            </select>
            <button onClick={() => setSlides([...slides, { type: 'Custom', title: '', body: '' }])}>Add slide</button>
            <button onClick={() => act(() => request(`${base}/deck`, { method: 'PUT', body: JSON.stringify({ template, slides }) }), 'Deck saved.')}>Save deck</button>
            <button onClick={() => download(`${base}/deck.pptx`, 'pitch-deck.pptx')}>Download PowerPoint</button>
          </div>
          {slides.length === 0 && <p>No slides yet. Add slides of the types you need.</p>}
          {slides.map((s, i) => (
            <div key={i} style={box}>
              <div style={row}>
                <b>{i + 1}</b>
                <select value={s.type} onChange={(e) => setSlides(slides.map((x, k) => k === i ? { ...x, type: e.target.value } : x))}>
                  {SLIDE_TYPES.map((t) => <option key={t}>{t}</option>)}
                </select>
                <input style={{ flex: 1, minWidth: 200 }} placeholder="Slide title" value={s.title}
                  onChange={(e) => setSlides(slides.map((x, k) => k === i ? { ...x, title: e.target.value } : x))} />
                <button onClick={() => moveSlide(i, -1)}>Up</button>
                <button onClick={() => moveSlide(i, 1)}>Down</button>
                <button onClick={() => setSlides(slides.filter((_, k) => k !== i))}>Remove</button>
              </div>
              <textarea style={{ width: '100%' }} rows={3} placeholder="Slide text" value={s.body}
                onChange={(e) => setSlides(slides.map((x, k) => k === i ? { ...x, body: e.target.value } : x))} />
            </div>
          ))}
        </section>
      )}

      {data && section === 'letters' && (
        <section>
          <div style={box}>
            <p>Query letters usually go to people who accept submissions. Check each recipient's submission rules first, because many professionals do not accept unsolicited material. ScriptIt only tracks your outreach and never sends email to industry contacts.</p>
            <div style={row}>
              <select value={letter.letter_type} onChange={(e) => setLetter({ ...letter, letter_type: e.target.value })}>
                {QUERY_TYPES.map((t) => <option key={t}>{t}</option>)}
              </select>
              <input placeholder="Recipient name" value={letter.recipient_name} onChange={(e) => setLetter({ ...letter, recipient_name: e.target.value })} />
              <input placeholder="Company" value={letter.company} onChange={(e) => setLetter({ ...letter, company: e.target.value })} />
            </div>
            <textarea style={{ width: '100%' }} rows={2} placeholder="Personal note about why you are writing to them (optional)"
              value={letter.personalization} onChange={(e) => setLetter({ ...letter, personalization: e.target.value })} />
            <div style={row}>
              <button onClick={async () => {
                setError(null);
                try {
                  const result = await request<unknown>(`${base}/query-suggestions`, {
                    method: 'POST',
                    body: JSON.stringify({ letter_type: letter.letter_type, recipient_name: letter.recipient_name, company: letter.company, personalization: letter.personalization }),
                  });
                  setLetterOptions(candidates(result));
                } catch (e) { setError((e as Error).message); }
              }}>Suggest drafts</button>
            </div>
            {letterOptions.map((text, i) => (
              <div key={i} style={box}>
                <pre style={{ whiteSpace: 'pre-wrap' }}>{text}</pre>
                <button onClick={() => setLetter({ ...letter, content: text })}>Use this draft</button>
              </div>
            ))}
            <textarea style={{ width: '100%' }} rows={8} placeholder="Letter text" value={letter.content}
              onChange={(e) => setLetter({ ...letter, content: e.target.value })} />
            <p>{letter.content.trim() ? letter.content.trim().split(/\s+/).length : 0} words</p>
            <button disabled={!letter.content.trim()} onClick={() => act(async () => {
              await request(`${base}/query-letters`, { method: 'POST', body: JSON.stringify({ ...letter, status: 'Draft', tracking_notes: '' }) });
              setLetter({ ...letter, content: '', recipient_name: '', company: '', personalization: '' });
              setLetterOptions([]);
            }, 'Letter saved.')}>Save letter</button>
          </div>
          {data.query_letters.map((l) => (
            <div key={l.id} style={box}>
              <div style={row}>
                <b>{l.recipient_name || 'No recipient'}</b> {l.company} ({l.letter_type})
                <select value={l.status} onChange={(e) => patchLetter(l, { status: e.target.value })}>
                  {LETTER_STATUS.map((s) => <option key={s}>{s}</option>)}
                </select>
              </div>
              <input style={{ width: '100%', marginBottom: 8 }} placeholder="Tracking notes" key={`n${l.id}${l.tracking_notes}`} defaultValue={l.tracking_notes}
                onBlur={(e) => { if (e.target.value !== l.tracking_notes) patchLetter(l, { tracking_notes: e.target.value }); }} />
              <textarea style={{ width: '100%' }} rows={5} key={`c${l.id}${l.content}`} defaultValue={l.content}
                onBlur={(e) => { if (e.target.value !== l.content) patchLetter(l, { content: e.target.value }); }} />
            </div>
          ))}
        </section>
      )}

      {data && section === 'protect' && (
        <section style={box}>
          <h2>Protect your work</h2>
          <p>This is a reminder list, not legal advice. Check current rules and fees where you live.</p>
          {Object.entries(data.protection).map(([key, done]) => (
            <label key={key} style={{ display: 'block', marginBottom: 8 }}>
              <input type="checkbox" checked={done}
                onChange={(e) => act(() => request(`${base}/protection/${key}`, { method: 'PUT', body: JSON.stringify({ completed: e.target.checked }) }))} />{' '}
              {data.protection_descriptions[key] ?? key}
            </label>
          ))}
        </section>
      )}

      {data && section === 'export' && (
        <section style={box}>
          <h2>Export submission package</h2>
          <p>Choose what goes into the package. Anything missing will be reported.</p>
          {[['pitch-deck', 'Pitch deck (PDF)'], ['script', 'Script'], ...DOCS].map(([key, label]) => (
            <label key={key} style={{ display: 'block' }}>
              <input type="checkbox" checked={pack.selection.includes(key)}
                onChange={(e) => setPack({ ...pack, selection: e.target.checked ? [...pack.selection, key] : pack.selection.filter((x) => x !== key) })} />{' '}
              {label}
            </label>
          ))}
          <div style={row}>
            <select value={pack.version} onChange={(e) => setPack({ ...pack, version: e.target.value })}>
              <option value="">Script version...</option>
              {versions.map((v) => <option key={v.id} value={v.id}>{v.label}</option>)}
            </select>
            <input placeholder="Watermark text (for the script)" value={pack.watermark} onChange={(e) => setPack({ ...pack, watermark: e.target.value })} />
            <button disabled={pack.selection.length === 0} onClick={() => download(`${base}/export-package`, 'submission-package.zip', {
              method: 'POST',
              body: JSON.stringify({ selection: pack.selection, script_version_id: pack.version ? Number(pack.version) : null, watermark: pack.watermark }),
            })}>Export</button>
          </div>
          <small>I have only seen the server handle "pitch-deck" and "script" for certain. If a document type is rejected, tell me the message.</small>
        </section>
      )}
    </main>
  );
}
