'use client';

import Link from 'next/link';
import { useCallback, useEffect, useMemo, useState } from 'react';

import {
  api,
  RewriteReport,
  RewriteRecommendation,
  RewriteTask,
  Screenplay,
  ScreenplayVersion,
} from '@/lib/api';

type Props = { params: { projectId: string } };
type Pass = RewriteReport['pass_name'];
type PassStatus = 'not-started' | 'analysed' | 'partial';

const PASS_GUIDE: Record<Pass, { summary: string; why: string }> = {
  Structure: {
    summary: 'Check dramatic shape, pacing, act turns, scene relevance, conflict, stakes, and ending against approved structure.',
    why: 'Review the story spine before fine-tuning language or character work.',
  },
  Character: {
    summary: 'Check motivation, arc progress, relationships, emotional credibility, and distinct voices against the approved bible.',
    why: 'A coherent character arc makes dialogue and polish work stronger.',
  },
  Dialogue: {
    summary: 'Review subtext, repetition, exposition, natural speech, character voice, and period or setting mismatches.',
    why: 'Sharpen dialogue after the structure and character engine are clear.',
  },
  Polish: {
    summary: 'Check readability, grammar, screenplay formatting, action clarity, transitions, and page economy.',
    why: 'Polish the draft without distorting dramatic intent. Formatting checks also work without AI.',
  },
};

const PASS_ORDER: Pass[] = ['Structure', 'Character', 'Dialogue', 'Polish'];

function message(error: unknown) {
  return error instanceof Error ? error.message : 'The rewrite request failed.';
}

function wordsIn(script: Screenplay | null) {
  return script?.elements.reduce(
    (total, element) => total + (element.text.match(/\b[\w'-]+\b/g)?.length ?? 0),
    0,
  ) ?? 0;
}

function recommendationStatusLabel(status: RewriteRecommendation['status']) {
  return {
    pending: 'Pending',
    accepted: 'Approved',
    dismissed: 'Dismissed',
    'fix-later': 'Fix later',
  }[status];
}

function severityLabel(severity: RewriteRecommendation['severity']) {
  return {
    'must-fix': 'Must fix',
    'should-fix': 'Should fix',
    optional: 'Optional',
  }[severity];
}

export default function RewritesPage({ params }: Props) {
  const projectId = Number(params.projectId);
  const [screenplay, setScreenplay] = useState<Screenplay | null>(null);
  const [versions, setVersions] = useState<ScreenplayVersion[]>([]);
  const [reports, setReports] = useState<RewriteReport[]>([]);
  const [tasks, setTasks] = useState<RewriteTask[]>([]);
  const [report, setReport] = useState<RewriteReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [activePass, setActivePass] = useState<Pass | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [aiConfigured, setAiConfigured] = useState<boolean | null>(null);
  const [filterSeverity, setFilterSeverity] = useState('all');
  const [filterCategory, setFilterCategory] = useState('all');
  const [filterStatus, setFilterStatus] = useState('all');
  const [editedSuggestions, setEditedSuggestions] = useState<Record<string, string>>({});

  const reload = useCallback(async () => {
    const [script, history, rewriteReports, rewriteTasks, ai] = await Promise.all([
      api.getScreenplay(projectId),
      api.screenplayVersions(projectId),
      api.rewriteReports(projectId),
      api.rewriteTasks(projectId),
      api.aiStatus(),
    ]);
    setScreenplay(script);
    setVersions(history);
    setReports(rewriteReports);
    setTasks(rewriteTasks);
    setAiConfigured(ai.configured);
    setReport((current) => current
      ? rewriteReports.find((item) => item.id === current.id) ?? rewriteReports[0] ?? null
      : rewriteReports[0] ?? null);
  }, [projectId]);

  useEffect(() => {
    let active = true;
    reload()
      .catch((reason: unknown) => {
        if (active) setError(message(reason));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [reload]);

  const hasFirstDraft = versions.some((version) => version.label.toLowerCase() === 'first draft');
  const sceneCount = screenplay?.elements.filter((element) => element.type === 'scene_heading').length ?? 0;
  const wordCount = wordsIn(screenplay);
  const approvedPassCount = PASS_ORDER.filter((pass) =>
    reports.some((item) => item.pass_name === pass && item.status === 'complete'),
  ).length;
  const passProgress = Math.round((approvedPassCount / PASS_ORDER.length) * 100);

  const latestReports = useMemo(() => {
    const latest = new Map<Pass, RewriteReport>();
    for (const item of reports) {
      if (!latest.has(item.pass_name)) latest.set(item.pass_name, item);
    }
    return latest;
  }, [reports]);

  const visibleRecommendations = useMemo(() => {
    if (!report) return [];
    return report.recommendations.filter((item) =>
      (filterSeverity === 'all' || item.severity === filterSeverity)
      && (filterCategory === 'all' || item.category === filterCategory)
      && (filterStatus === 'all' || item.status === filterStatus),
    );
  }, [filterCategory, filterSeverity, filterStatus, report]);

  const addressedCount = report?.recommendations.filter((item) => item.status !== 'pending').length ?? 0;
  const recommendationProgress = report?.recommendations.length
    ? Math.round((addressedCount / report.recommendations.length) * 100)
    : 0;
  const categories = Array.from(new Set(report?.recommendations.map((item) => item.category) ?? []));

  async function markFirstDraftComplete() {
    if (!screenplay) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await api.saveScreenplay(projectId, {
        elements: screenplay.elements,
        title_page: screenplay.title_page,
        settings: screenplay.settings,
        source: 'manual',
        label: 'First Draft',
        snapshot: true,
      });
      await reload();
      setNotice('First Draft snapshot saved. It will remain available in screenplay versions.');
    } catch (reason) {
      setError(message(reason));
    } finally {
      setBusy(false);
    }
  }

  async function analyze(pass: Pass) {
    setBusy(true);
    setActivePass(pass);
    setError('');
    setNotice('');
    try {
      const result = await api.analyzeRewritePass(projectId, pass);
      setReport(result);
      await reload();
      setReport(result);
      if (result.status === 'partial') {
        setError(result.summary.partial_error || 'The report is partial. Retry analysis to continue.');
      }
    } catch (reason) {
      setError(message(reason));
    } finally {
      setBusy(false);
      setActivePass(null);
    }
  }

  async function updateRecommendation(
    recommendation: RewriteRecommendation,
    action: 'accepted' | 'dismissed' | 'fix-later',
  ) {
    if (!report) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const updated = await api.updateRewriteRecommendation(projectId, report.id, recommendation.id, action);
      setReport(updated);
      await reload();
      setReport(updated);
      setNotice(action === 'accepted' ? 'Structural task added to Rewrite tasks.' : `Recommendation marked ${recommendationStatusLabel(action).toLowerCase()}.`);
    } catch (reason) {
      setError(message(reason));
    } finally {
      setBusy(false);
    }
  }

  async function applyRecommendation(recommendation: RewriteRecommendation) {
    if (!report) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const edited = editedSuggestions[recommendation.id];
      await api.applyRewriteRecommendation(
        projectId,
        report.id,
        recommendation.id,
        edited === undefined ? undefined : edited,
      );
      await reload();
      setNotice('Suggestion applied to the screenplay. A snapshot was saved first.');
    } catch (reason) {
      setError(message(reason));
    } finally {
      setBusy(false);
    }
  }

  function passStatus(pass: Pass): PassStatus {
    const latest = latestReports.get(pass);
    if (!latest) return 'not-started';
    return latest.status === 'partial' || latest.status === 'in-progress' ? 'partial' : 'analysed';
  }

  if (loading) {
    return <main style={{ padding: '2rem' }}><p>Loading rewrite workspace…</p></main>;
  }

  if (!screenplay || !screenplay.elements.some((element) => element.text.trim())) {
    return (
      <main style={{ padding: '2rem' }}>
        <p className="eyebrow">Stage Five · Rewrites</p>
        <h1>First draft required</h1>
        <p>Rewrites require screenplay content and a completed First Draft snapshot.</p>
        <Link href={`/projects/${projectId}/screenplay`} className="primary-button">Go to screenplay editor</Link>
      </main>
    );
  }

  if (!hasFirstDraft) {
    return (
      <main style={{ padding: '2rem', maxWidth: 760 }}>
        <p className="eyebrow">Stage Five · Rewrites</p>
        <h1>Mark the First Draft complete</h1>
        <p>
          This saves an immutable snapshot before any rewrite analysis. If the script is only partly written,
          you can still mark it complete, but reports will evaluate the content currently in the editor.
        </p>
        <button type="button" className="primary-button" disabled={busy} onClick={() => void markFirstDraftComplete()}>
          {busy ? 'Saving snapshot…' : 'Mark first draft complete'}
        </button>
        {error && <p className="form-error" role="alert">{error}</p>}
      </main>
    );
  }

  return (
    <main style={{ padding: '2rem', display: 'grid', gap: '1.5rem' }}>
      <header>
        <p className="eyebrow">Stage Five · Rewrites</p>
        <h1>Rewrite workspace</h1>
        <p>Reports are suggestions only. Nothing changes in the screenplay unless you explicitly apply a text suggestion.</p>
      </header>

      {aiConfigured === false && (
        <section className="ai-not-configured" role="status">
          <strong>AI not configured</strong>
          <p>AI rewrite reports are unavailable until a provider is configured. The Polish pass still runs rule-based formatting checks.</p>
        </section>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="form-success" role="status">{notice}</p>}

      <section style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '1rem' }}>
        {[
          { label: 'Scenes', value: String(sceneCount) },
          { label: 'Words', value: String(wordCount) },
          { label: 'Screenplay versions', value: String(versions.length) },
          { label: 'Passes analysed', value: `${passProgress}%` },
        ].map((item) => (
          <div key={item.label} style={{ border: '1px solid var(--border, #d0d7de)', borderRadius: 12, padding: '1rem' }}>
            <div style={{ fontSize: 12, opacity: 0.75 }}>{item.label}</div>
            <strong style={{ fontSize: 28 }}>{item.value}</strong>
          </div>
        ))}
      </section>

      <section style={{ display: 'grid', gap: '1rem' }}>
        <div>
          <h2>Rewrite passes</h2>
          <p>Recommended order: Structure, Character, Dialogue, Polish. You can run or re-run any pass at any time.</p>
        </div>
        <div style={{ display: 'grid', gap: '0.75rem' }}>
          {PASS_ORDER.map((pass) => {
            const latest = latestReports.get(pass);
            const status = passStatus(pass);
            const disabled = busy || (pass !== 'Polish' && aiConfigured !== true);
            return (
              <article key={pass} style={{ display: 'grid', gap: '0.6rem', border: '1px solid var(--border, #d0d7de)', borderRadius: 12, padding: '1rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
                  <div>
                    <strong>{pass}</strong>
                    <span style={{ marginLeft: 12, fontSize: 13, opacity: 0.75 }}>
                      {status === 'not-started' ? 'Not started' : status === 'partial' ? 'Partial report' : 'Analysed'}
                    </span>
                  </div>
                  <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                    {latest && <button type="button" className="secondary-button" onClick={() => setReport(latest)}>Open latest report</button>}
                    <button type="button" className="primary-button" disabled={disabled} onClick={() => void analyze(pass)}>
                      {activePass === pass ? 'Analysing…' : latest ? 'Analyse again' : 'Analyse'}
                    </button>
                  </div>
                </div>
                <p style={{ margin: 0 }}>{PASS_GUIDE[pass].summary}</p>
                <small style={{ opacity: 0.75 }}>{PASS_GUIDE[pass].why}</small>
                {activePass === pass && (
                  <div role="status" aria-live="polite">
                    <progress style={{ width: '100%' }} />
                    <small>Analysing the screenplay in scene-preserving chunks…</small>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      </section>

      {report && (
        <section style={{ display: 'grid', gap: '1rem', border: '1px solid var(--border, #d0d7de)', borderRadius: 12, padding: '1rem' }}>
          <header style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', flexWrap: 'wrap' }}>
            <div>
              <p className="eyebrow">Suggestion · report #{report.id}</p>
              <h2>{report.pass_name} pass report</h2>
              <p>{new Date(report.created_at).toLocaleString()} · {report.status}</p>
            </div>
            <label>
              Previous reports{' '}
              <select value={report.id} onChange={(event) => {
                const selected = reports.find((item) => item.id === Number(event.target.value));
                if (selected) setReport(selected);
              }}>
                {reports.map((item) => (
                  <option key={item.id} value={item.id}>
                    #{item.id} · {item.pass_name} · {new Date(item.created_at).toLocaleDateString()}
                  </option>
                ))}
              </select>
            </label>
          </header>
          {report.status === 'partial' && (
            <p className="form-error" role="alert">
              Partial report: {report.summary.chunks_completed ?? 0} of {report.summary.chunks_total ?? '?'} chunks completed.
              {report.summary.partial_error ? ` ${report.summary.partial_error}` : ''}
              <button type="button" className="secondary-button" disabled={busy} onClick={() => void analyze(report.pass_name)}>Retry analysis</button>
            </p>
          )}
          {report.summary.rule_based && <p className="notice">Rule-based Polish checks; no AI was used.</p>}
          {report.summary.rule_based_checks && <p className="notice">This AI report also includes deterministic formatting checks.</p>}
          {report.summary.stats && (
            <p>
              {report.summary.stats.estimated_pages !== undefined
                ? `Estimated pages: ${report.summary.stats.estimated_pages}`
                : ''}
              {report.summary.stats.target_pages
                ? ` · Target: about ${report.summary.stats.target_pages} pages`
                : ''}
            </p>
          )}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem' }}>
            {[
              ['Strengths', report.summary.strengths],
              ['Main concerns', report.summary.main_concerns],
              ['Priority order', report.summary.priority_order],
            ].map(([label, values]) => (
              <section key={String(label)}>
                <h3>{label}</h3>
                <ul>{(Array.isArray(values) ? values : []).map((value, index) => <li key={`${label}-${index}`}>{String(value)}</li>)}</ul>
              </section>
            ))}
          </div>
          <div>
            <strong>Recommendations addressed: {addressedCount} / {report.recommendations.length}</strong>
            <progress value={recommendationProgress} max={100} style={{ display: 'block', width: '100%' }} />
          </div>
          <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
            <label>Severity{' '}
              <select value={filterSeverity} onChange={(event) => setFilterSeverity(event.target.value)}>
                <option value="all">All</option>
                <option value="must-fix">Must fix</option>
                <option value="should-fix">Should fix</option>
                <option value="optional">Optional</option>
              </select>
            </label>
            <label>Category{' '}
              <select value={filterCategory} onChange={(event) => setFilterCategory(event.target.value)}>
                <option value="all">All</option>
                {categories.map((category) => <option key={category}>{category}</option>)}
              </select>
            </label>
            <label>Status{' '}
              <select value={filterStatus} onChange={(event) => setFilterStatus(event.target.value)}>
                <option value="all">All</option>
                <option value="pending">Pending</option>
                <option value="accepted">Approved</option>
                <option value="dismissed">Dismissed</option>
                <option value="fix-later">Fix later</option>
              </select>
            </label>
          </div>
          <div style={{ display: 'grid', gap: '0.75rem' }}>
            {visibleRecommendations.map((item) => (
              <RecommendationCard
                key={item.id}
                projectId={projectId}
                item={item}
                busy={busy}
                editedSuggestion={editedSuggestions[item.id] ?? item.suggested_alternative}
                onEdit={(text) => setEditedSuggestions((current) => ({ ...current, [item.id]: text }))}
                onApply={() => void applyRecommendation(item)}
                onStatus={(action) => void updateRecommendation(item, action)}
              />
            ))}
            {!visibleRecommendations.length && <p>No recommendations match these filters.</p>}
          </div>
        </section>
      )}

      <section style={{ display: 'grid', gap: '0.75rem' }}>
        <h2>Rewrite tasks</h2>
        {tasks.length ? tasks.map((task) => (
          <article key={task.id} style={{ border: '1px solid var(--border, #d0d7de)', borderRadius: 10, padding: '0.9rem' }}>
            <strong>{task.scene_number ? `Scene ${task.scene_number} · ` : ''}Structural revision</strong>
            <p>{task.description}</p>
            <Link href={`/projects/${projectId}/screenplay`}>Open screenplay editor</Link>
          </article>
        )) : <p>No structural rewrite tasks yet.</p>}
      </section>

      <section style={{ border: '1px solid var(--border, #d0d7de)', borderRadius: 12, padding: '1rem' }}>
        <h2>Version history</h2>
        <ul>
          {versions.map((version) => (
            <li key={version.id}>{version.label} · {new Date(version.created_at).toLocaleString()}</li>
          ))}
        </ul>
      </section>
    </main>
  );
}

function RecommendationCard({
  projectId,
  item,
  busy,
  editedSuggestion,
  onEdit,
  onApply,
  onStatus,
}: {
  projectId: number;
  item: RewriteRecommendation;
  busy: boolean;
  editedSuggestion: string;
  onEdit: (text: string) => void;
  onApply: () => void;
  onStatus: (action: 'accepted' | 'dismissed' | 'fix-later') => void;
}) {
  return (
    <article style={{ border: '1px solid var(--border, #d0d7de)', borderRadius: 10, padding: '1rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', flexWrap: 'wrap' }}>
        <div>
          <strong>{item.issue}</strong>
          <p style={{ margin: '0.35rem 0' }}>
            {item.scene_number ? `Scene ${item.scene_number} · ` : ''}{item.category} · {severityLabel(item.severity)}
            {item.target_element_id && <> · <Link href={`/projects/${projectId}/screenplay#element-${item.target_element_id}`}>Open location</Link></>}
          </p>
        </div>
        <strong>{recommendationStatusLabel(item.status)}</strong>
      </div>
      {item.original_passage && (
        <blockquote style={{ borderLeft: '3px solid #9a6700', paddingLeft: '0.75rem', margin: '0.8rem 0' }}>
          <strong>Original passage</strong>
          <p style={{ whiteSpace: 'pre-wrap' }}>{item.original_passage}</p>
        </blockquote>
      )}
      <p>{item.explanation}</p>
      {item.suggested_alternative && (
        <blockquote style={{ borderLeft: '3px solid #238636', paddingLeft: '0.75rem', margin: '0.8rem 0' }}>
          <strong>Suggestion · not applied</strong>
          <p style={{ whiteSpace: 'pre-wrap' }}>{item.suggested_alternative}</p>
        </blockquote>
      )}
      {item.applyable && item.status === 'pending' && (
        <label style={{ display: 'grid', gap: '0.35rem' }}>
          Edit suggestion before applying
          <textarea
            rows={4}
            value={editedSuggestion}
            onChange={(event) => onEdit(event.target.value)}
          />
        </label>
      )}
      {item.expected_improvement && <p><strong>Expected improvement:</strong> {item.expected_improvement}</p>}
      <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
        {item.status === 'pending' && item.recommendation_type === 'structural' && (
          <button type="button" className="primary-button" disabled={busy} onClick={() => onStatus('accepted')}>
            Approve as rewrite task
          </button>
        )}
        {item.status === 'pending' && item.applyable && (
          <button type="button" className="primary-button" disabled={busy} onClick={onApply}>
            Apply suggestion
          </button>
        )}
        {item.status === 'pending' && (
          <>
            <button type="button" className="secondary-button" disabled={busy} onClick={() => onStatus('fix-later')}>Fix later</button>
            <button type="button" className="text-button" disabled={busy} onClick={() => onStatus('dismissed')}>Dismiss</button>
          </>
        )}
      </div>
      {item.recommendation_type === 'text' && !item.applyable && item.status === 'pending' && (
        <p className="notice">
          {item.suggested_alternative
            ? 'The quoted passage no longer matches an exact screenplay element, so it cannot be applied automatically. Re-run the pass against the current draft.'
            : 'No direct replacement was provided for this rule-based flag. Review it in the screenplay editor and make any change manually.'}
        </p>
      )}
      {item.applied && <p className="form-success">Applied to the screenplay after saving a version snapshot.</p>}
    </article>
  );
}
