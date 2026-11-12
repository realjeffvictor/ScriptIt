'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { FormEvent, ReactNode, useEffect, useMemo, useRef, useState } from 'react';

import { api, Project, ScreenplaySelectionTarget, User } from '@/lib/api';

const stages = [
  'Story Development',
  'Screenplay',
  'Structure',
  'Rewrites',
  'Feedback',
  'Packaging',
  'Pre-production',
  'Shooting Script',
  'Shot List',
  'Storyboard',
];

const modes = [
  'Story Consultant',
  'Character Development Specialist',
  'Historical and Cultural Research Assistant',
  'Continuity Checker',
  'General Chat',
  'Story Structure Consultant',
  'Screenplay Writer',
  'Script Doctor',
  'Dialogue Specialist',
];

function isPublicPath(path: string) {
  return ['/login', '/register', '/forgot-password', '/reset-password'].some(
    (route) => path === route || path.startsWith(`${route}/`),
  );
}

function messageFromBody(body: string, fallback: string) {
  try {
    const data = JSON.parse(body);
    return typeof data.detail === 'string' ? data.detail : fallback;
  } catch {
    return fallback;
  }
}

function screenplayAlternatives(response: string) {
  const markers = Array.from(response.matchAll(/Alternative\s+\d+\s*:/gi));
  if (!markers.length) return [response.trim()];
  return markers.slice(0, 3).map((marker, index) => {
    const start = (marker.index ?? 0) + marker[0].length;
    const end = markers[index + 1]?.index ?? response.length;
    return response.slice(start, end).trim();
  }).filter(Boolean);
}

function AssistantPanel({ projectId }: { projectId: number }) {
  const [collapsed, setCollapsed] = useState(false);
  const [configured, setConfigured] = useState<boolean | null>(null);
  const [missingVariable, setMissingVariable] = useState<string | null>(null);
  const [productionType, setProductionType] = useState<Project['production_type'] | null>(null);
  const [mode, setMode] = useState(modes[0]);
  const [prompt, setPrompt] = useState('');
  const [targetField, setTargetField] = useState('');
  const [correction, setCorrection] = useState('');
  const [corrections, setCorrections] = useState<Array<{ id: number; note: string }>>([]);
  const [streamText, setStreamText] = useState('');
  const [suggestionId, setSuggestionId] = useState<number | null>(null);
  const [editedText, setEditedText] = useState('');
  const [editing, setEditing] = useState(false);
  const [editingAlternative, setEditingAlternative] = useState<number | null>(null);
  const [screenplayTarget, setScreenplayTarget] = useState<ScreenplaySelectionTarget | null>(null);
  const [loading, setLoading] = useState(false);
  const [savingCorrection, setSavingCorrection] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const streamFailure = useRef<string | null>(null);

  useEffect(() => {
    let active = true;
    function handlePrompt(event: Event) {
      const request = event as CustomEvent<{
        message?: string;
        targetField?: string;
        screenplayTarget?: ScreenplaySelectionTarget;
      }>;
      setPrompt(request.detail.message || '');
      setTargetField(request.detail.targetField || '');
      setScreenplayTarget(request.detail.screenplayTarget ?? null);
      setEditingAlternative(null);
      setCollapsed(false);
    }
    window.addEventListener('scriptforge:assistant-prompt', handlePrompt);
    Promise.all([api.aiStatus(), api.listProjectNotes(projectId), api.getProject(projectId)])
      .then(([status, notes, project]) => {
        if (!active) return;
        setConfigured(status.configured);
        setMissingVariable(status.missing_variable);
        setCorrections(notes);
        setProductionType(project.production_type);
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : 'AI settings could not be loaded.');
      });
    return () => {
      active = false;
      window.removeEventListener('scriptforge:assistant-prompt', handlePrompt);
    };
  }, [projectId]);

  function parseEvents(buffer: string, flush = false) {
    const blocks = buffer.split(/\r?\n\r?\n/);
    const remainder = flush ? '' : blocks.pop() ?? '';
    for (const block of flush ? blocks.concat(blocks.length ? [] : [buffer]) : blocks) {
      if (!block.trim()) continue;
      const eventType = block.match(/^event:\s*(.+)$/m)?.[1]?.trim();
      const dataLine = block.match(/^data:\s*(.+)$/m)?.[1];
      if (!dataLine) continue;
      let payload: { token?: string; suggestion_id?: number; message?: string };
      try {
        payload = JSON.parse(dataLine);
      } catch {
        continue;
      }
      if (payload.token) {
        setStreamText((current) => current + payload.token);
        setEditedText((current) => current + payload.token);
      }
      if (eventType === 'done' && payload.suggestion_id) setSuggestionId(payload.suggestion_id);
      if (eventType === 'error') {
        streamFailure.current = payload.message || 'AI request failed.';
        setError(streamFailure.current);
      }
    }
    return remainder;
  }

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!prompt.trim() || loading || !configured) return;
    setError('');
    setNotice('');
    setSuggestionId(null);
    setStreamText('');
    setEditedText('');
    setEditing(false);
    streamFailure.current = null;
    setLoading(true);
    try {
      const response = await api.chat(projectId, prompt, mode, targetField || null);
      if (!response.ok) {
        throw new Error(messageFromBody(await response.text(), `AI request failed (${response.status}).`));
      }
      if (!response.body) throw new Error('The AI provider returned no response stream.');
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split(/\r?\n\r?\n/);
        buffer = parts.pop() ?? '';
        parseEvents(parts.join('\n\n') + (parts.length ? '\n\n' : ''), true);
      }
      buffer += decoder.decode();
      if (buffer.trim()) parseEvents(buffer, true);
      if (streamFailure.current) throw new Error(streamFailure.current);
      setPrompt('');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'AI request failed.');
    } finally {
      setLoading(false);
    }
  }

  async function resolveSuggestion(action: 'accepted' | 'edited' | 'dismissed', chosenText?: string) {
    if (!suggestionId) return;
    setError('');
    try {
      const result = await api.updateSuggestion(
        projectId,
        suggestionId,
        action,
        chosenText ?? (action === 'edited' ? editedText : undefined),
        targetField || null,
      );
      if (result.story) {
        window.dispatchEvent(new CustomEvent('scriptforge:story-update', { detail: result.story }));
      }
      if (action !== 'dismissed' && screenplayTarget) {
        window.dispatchEvent(new CustomEvent('scriptforge:screenplay-suggestion-accepted', {
          detail: { target: screenplayTarget, text: chosenText ?? editedText },
        }));
      }
      setNotice(action === 'dismissed' ? 'Suggestion dismissed.' : 'Your choice has been saved.');
      setSuggestionId(null);
      setScreenplayTarget(null);
      setEditingAlternative(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Suggestion could not be saved.');
    }
  }

  async function saveCorrection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!correction.trim()) return;
    setSavingCorrection(true);
    setError('');
    try {
      const saved = await api.addProjectNote(projectId, correction);
      setCorrections((current) => [saved, ...current]);
      setCorrection('');
      setNotice('Correction saved. The assistant will use it in future replies.');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Correction could not be saved.');
    } finally {
      setSavingCorrection(false);
    }
  }

  return (
    <aside className={`assistant-panel ${collapsed ? 'is-collapsed' : ''}`} aria-label="AI assistant">
      <div className="assistant-header">
        {!collapsed && <div><p className="eyebrow">Project-aware</p><h2>AI Assistant</h2></div>}
        <button
          type="button"
          className="icon-button"
          aria-label={collapsed ? 'Expand assistant' : 'Collapse assistant'}
          onClick={() => setCollapsed((value) => !value)}
        >
          {collapsed ? '←' : '→'}
        </button>
      </div>
      {!collapsed && (
        <div className="assistant-content">
          {!configured && configured !== null && (
            <div className="ai-not-configured" role="status">
              <strong>AI not configured</strong>
              <p>Set <code>{missingVariable || 'AI_API_KEY'}</code> in <code>scriptforge/backend/.env</code>, then restart the API.</p>
            </div>
          )}
          {configured === null && <p className="muted-copy">Checking AI configuration…</p>}
          <label className="assistant-label">Mode
            <select value={mode} onChange={(event) => setMode(event.target.value)}>
              {modes.map((item) => <option key={item}>{item}</option>)}
            </select>
          </label>
          <div className="assistant-facts">
            Uses this project&apos;s current development, approved story bible, characters, and your corrections.
          </div>
          <form onSubmit={sendMessage} className="assistant-form">
            <label className="assistant-label">Request or evaluation
              <textarea
                rows={5}
                value={prompt}
                onChange={(event) => setPrompt(event.target.value)}
                placeholder="Ask for a critique, alternatives, a continuity check, or research questions…"
              />
            </label>
            <label className="assistant-label">On accept, insert into
              <select value={targetField} onChange={(event) => setTargetField(event.target.value)}>
                <option value="">Keep as a suggestion only</option>
                <option value="logline">Logline</option>
                <option value="premise">Premise</option>
                <option value="theme_question">Theme question</option>
                <option value="deeper_meaning">Deeper meaning</option>
                <option value="audience_response">Audience response</option>
                <option value="synopsis">Synopsis</option>
                <option value="assessment">Development assessment</option>
                {productionType === 'television-series' && <>
                  <option value="series.logline">Series logline</option>
                  <option value="series.premise">Series premise</option>
                  <option value="series.synopsis">Series synopsis</option>
                </>}
                {productionType === 'documentary' && <>
                  <option value="documentary.subject">Documentary subject</option>
                  <option value="documentary.central_question">Documentary central question</option>
                  <option value="documentary.thesis">Documentary thesis</option>
                  <option value="documentary.research_direction">Research direction</option>
                </>}
              </select>
            </label>
            <button type="submit" className="primary-button" disabled={!configured || loading || !prompt.trim()}>
              {loading ? 'Thinking…' : error && prompt.trim() ? 'Retry request' : 'Ask the assistant'}
            </button>
          </form>
          {(streamText || loading) && (screenplayTarget && suggestionId ? (
            <div aria-live="polite">
              {screenplayAlternatives(streamText).map((alternative, index) => (
                <article className="suggestion-card" key={`${suggestionId}-${index}`}>
                  <span className="suggestion-label">Suggestion {index + 1} · not applied</span>
                  {editingAlternative === index ? (
                    <textarea
                      aria-label={`Edit suggestion ${index + 1}`}
                      value={editedText}
                      onChange={(event) => setEditedText(event.target.value)}
                    />
                  ) : <p>{alternative}</p>}
                  <div className="assistant-actions">
                    <button type="button" className="secondary-button" onClick={() => {
                      if (editingAlternative === index) {
                        setEditingAlternative(null);
                      } else {
                        setEditedText(alternative);
                        setEditingAlternative(index);
                      }
                    }}>{editingAlternative === index ? 'Cancel edit' : 'Edit'}</button>
                    <button
                      type="button"
                      className="secondary-button"
                      onClick={() => void resolveSuggestion(
                        editingAlternative === index ? 'edited' : 'accepted',
                        editingAlternative === index ? editedText : alternative,
                      )}
                    >Accept</button>
                    <button type="button" className="text-button" onClick={() => void resolveSuggestion('dismissed')}>
                      Dismiss
                    </button>
                  </div>
                </article>
              ))}
            </div>
          ) : (
            <article className="suggestion-card" aria-live="polite">
              <span className="suggestion-label">Suggestion · not applied</span>
              <p>{streamText || 'Waiting for the assistant…'}</p>
              {suggestionId && (
                <>
                  {editing && (
                    <textarea
                      aria-label="Edit AI suggestion"
                      value={editedText}
                      onChange={(event) => setEditedText(event.target.value)}
                    />
                  )}
                  <div className="assistant-actions">
                    <button type="button" className="secondary-button" onClick={() => setEditing((value) => !value)}>
                      {editing ? 'Cancel edit' : 'Edit'}
                    </button>
                    <button type="button" className="secondary-button" onClick={() => resolveSuggestion(editing ? 'edited' : 'accepted')}>
                      {editing ? 'Accept edited' : 'Accept'}
                    </button>
                    <button type="button" className="text-button" onClick={() => resolveSuggestion('dismissed')}>
                      Dismiss
                    </button>
                  </div>
                </>
              )}
            </article>
          ))}
          {error && <p className="form-error" role="alert">{error}</p>}
          {notice && <p className="form-success" role="status">{notice}</p>}
          <details className="correction-details">
            <summary>Correct the assistant&apos;s understanding</summary>
            <form onSubmit={saveCorrection} className="assistant-form">
              <label className="assistant-label">Writer correction / context rule
                <textarea
                  rows={3}
                  value={correction}
                  onChange={(event) => setCorrection(event.target.value)}
                  placeholder="For example: The village has no electricity before 1982."
                />
              </label>
              <button type="submit" className="secondary-button" disabled={savingCorrection || !correction.trim()}>
                {savingCorrection ? 'Saving…' : 'Save correction'}
              </button>
            </form>
            {corrections.length > 0 && (
              <ul className="correction-list">
                {corrections.map((item) => <li key={item.id}>{item.note}</li>)}
              </ul>
            )}
          </details>
          <p className="ai-privacy-note">Your project context is sent to the configured AI provider only when you submit a request.</p>
        </div>
      )}
    </aside>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isPublic = isPublicPath(pathname);
  const [user, setUser] = useState<User | null>(null);
  const [authLoading, setAuthLoading] = useState(!isPublic);
  const [authError, setAuthError] = useState('');
  const [navOpen, setNavOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [focusMode, setFocusMode] = useState(false);
  const projectId = useMemo(() => {
    const match = pathname.match(/^\/projects\/(\d+)\/(?:story|screenplay)(?:\/|$)/);
    return match ? Number(match[1]) : null;
  }, [pathname]);

  useEffect(() => {
    function handleFocusMode(event: Event) {
      setFocusMode((event as CustomEvent<{ active: boolean }>).detail.active);
    }
    window.addEventListener('scriptforge:focus-mode', handleFocusMode);
    return () => window.removeEventListener('scriptforge:focus-mode', handleFocusMode);
  }, []);

  useEffect(() => {
    if (isPublic) {
      setAuthLoading(false);
      return;
    }
    let active = true;
    api.me()
      .then((currentUser) => {
        if (active) {
          setUser(currentUser);
          setAuthError('');
        }
      })
      .catch((reason: unknown) => {
        if (!active) return;
        if (reason instanceof Error && reason.message.includes('sign in')) {
          router.replace('/login');
        } else {
          setAuthError(reason instanceof Error ? reason.message : 'Your account could not be loaded.');
        }
      })
      .finally(() => { if (active) setAuthLoading(false); });
    return () => { active = false; };
  }, [isPublic, pathname, router]);

  async function signOut() {
    try {
      await api.logout();
      router.replace('/login');
      router.refresh();
    } catch (reason) {
      setAuthError(reason instanceof Error ? reason.message : 'Could not sign out.');
    }
  }

  if (isPublic) return <>{children}</>;
  if (authLoading) return <main className="auth-loading">Opening your private workspace…</main>;
  if (!user) {
    return (
      <main className="auth-loading">
        <p role="alert">{authError || 'Redirecting to sign in…'}</p>
        {authError && <button className="secondary-button" onClick={() => window.location.reload()}>Retry</button>}
      </main>
    );
  }

  return (
    <div className={`app-layout ${projectId ? 'has-assistant' : ''} ${sidebarCollapsed ? 'nav-collapsed' : ''} ${focusMode ? 'focus-mode' : ''}`}>
      <aside className={`left-sidebar ${navOpen ? 'mobile-open' : ''}`}>
        <Link href="/dashboard" className="brand-lockup">
          <span className="brand-mark">SF</span>
          <span>ScriptForge<small>STORY DEVELOPMENT</small></span>
        </Link>
        <button
          type="button"
          className="mobile-nav-toggle"
          aria-expanded={navOpen}
          aria-label={navOpen ? 'Close navigation' : 'Open navigation'}
          onClick={() => setNavOpen((current) => !current)}
        >
          {navOpen ? '×' : '☰'}
        </button>
        <button
          type="button"
          className="desktop-nav-collapse"
          aria-expanded={!sidebarCollapsed}
          aria-label={sidebarCollapsed ? 'Expand navigation' : 'Collapse navigation'}
          onClick={() => setSidebarCollapsed((current) => !current)}
        >
          {sidebarCollapsed ? '»' : '«'}
        </button>
        <nav className="side-nav" aria-label="Main navigation">
          <span className="nav-heading">Workspace</span>
          <Link href="/dashboard" className={pathname === '/dashboard' ? 'selected' : ''}>Overview</Link>
          <Link href="/projects" className={pathname === '/projects' ? 'selected' : ''}>My projects</Link>
          <span className="nav-heading stage-heading">Development stages</span>
          {stages.map((stage, index) => (
            index === 0 ? (
              <Link
                key={stage}
                href={projectId ? `/projects/${projectId}/story` : '/projects'}
                className={pathname.includes('/story') ? 'selected stage-link' : 'stage-link'}
              >
                <span className="stage-number">01</span>{stage}
              </Link>
            ) : index === 1 ? (
              <Link
                key={stage}
                href={projectId ? `/projects/${projectId}/screenplay` : '/projects'}
                className={pathname.includes('/screenplay') ? 'selected stage-link' : 'stage-link'}
              >
                <span className="stage-number">02</span>{stage}
              </Link>
            ) : index === 2 ? (
              <Link
                key={stage}
                href={projectId ? `/projects/${projectId}/structure` : '/projects'}
                className={pathname.includes('/structure') ? 'selected stage-link' : 'stage-link'}
              >
                <span className="stage-number">03</span>{stage}
              </Link>
            ) : index === 3 ? (
              <Link
                key={stage}
                href={projectId ? `/projects/${projectId}/rewrites` : '/projects'}
                className={pathname.includes('/rewrites') ? 'selected stage-link' : 'stage-link'}
              >
                <span className="stage-number">04</span>{stage}
              </Link>
            ) : (
              <span key={stage} className="stage-disabled" title="Coming in a later phase">
                <span className="stage-number">{String(index + 1).padStart(2, '0')}</span>
                <span>{stage}<small>Coming in a later phase</small></span>
                <span aria-hidden="true">⌑</span>
              </span>
            )
          ))}
        </nav>
        <div className="sidebar-account">
          <span className="avatar">{user.name.trim().slice(0, 1).toUpperCase()}</span>
          <Link href="/profile" className="account-name">{user.name}<small>{user.email}</small></Link>
          <button type="button" className="text-button" onClick={signOut} aria-label="Sign out">↗</button>
        </div>
      </aside>
      <main className="main-workspace">
        {authError && <p className="form-error shell-error" role="alert">{authError}</p>}
        {children}
      </main>
      {projectId ? <AssistantPanel key={projectId} projectId={projectId} /> : null}
    </div>
  );
}
