'use client';

import Link from 'next/link';
import { DragEvent, useCallback, useEffect, useMemo, useState } from 'react';

import {
  api,
  StructureAlternative,
  StructureBeat,
  StructureData,
  StructureScene,
} from '@/lib/api';

import styles from './structure.module.css';

type Props = { params: { projectId: string } };
type Tab = 'beats' | 'treatment' | 'outline' | 'series' | 'episode' | 'documentary';
type DocItem = Record<string, unknown> & {
  id: string;
  type: string;
  title: string;
  description: string;
  status: string;
  source_reference?: string;
  footage_required?: string;
};

const templates: Record<string, string[]> = {
  'three-act': [
    'Opening Image', 'Protagonist Introduced', 'World Established', 'Inciting Incident',
    'First Act Break', 'Rising Conflict', 'Complications', 'Midpoint', 'Escalation',
    'All Is Lost', 'Dark Night of the Soul', 'Second Act Break', 'Climax',
    'Final Confrontation', 'Resolution', 'Final Image',
  ],
  'save-the-cat': [
    'Opening Image', 'Theme Stated', 'Set-Up', 'Catalyst', 'Debate', 'Break into Two',
    'B Story', 'Fun and Games', 'Midpoint', 'Bad Guys Close In', 'All Is Lost',
    'Dark Night of the Soul', 'Break into Three', 'Finale', 'Final Image',
  ],
  'hero-journey': [
    'Ordinary World', 'Call to Adventure', 'Refusal', 'Meeting the Mentor', 'Crossing the Threshold',
    'Tests and Allies', 'Approach', 'Ordeal', 'Reward', 'Road Back', 'Resurrection', 'Return with Elixir',
  ],
  sequence: ['Opening', 'Sequence One', 'Sequence Two', 'Sequence Three', 'Sequence Four', 'Sequence Five', 'Sequence Six', 'Sequence Seven', 'Sequence Eight', 'Resolution'],
  'five-act': ['Exposition', 'Rising Action', 'Climax', 'Falling Action', 'Denouement'],
  freytag: ['Exposition', 'Inciting Incident', 'Rising Action', 'Climax', 'Falling Action', 'Catastrophe'],
  nonlinear: ['Opening', 'Movement One', 'Movement Two', 'Movement Three', 'Convergence', 'Resolution'],
};

const docStatuses = ['Confirmed', 'Interview Material', 'Proposed Narration', 'Needs Verification'];

function makeBeat(title = 'New Beat'): StructureBeat {
  return { id: crypto.randomUUID(), title, description: '', act: 'Act One' };
}
function makeScene(): StructureScene {
  return {
    id: crypto.randomUUID(), heading: 'INT.', location: '', time: 'DAY', characters: [],
    what_happens: '', objective: '', conflict: '', emotional_development: '',
    information_revealed: '', story_change: '', connection_next: '', beat_id: null, status: 'idea',
  };
}
function makeDocItem(type = 'research'): DocItem {
  return {
    id: crypto.randomUUID(), type, title: '', description: '', status: 'Needs Verification',
    source_reference: '', footage_required: '',
  };
}
function errorText(error: unknown) {
  return error instanceof Error ? error.message : 'Structure could not be saved.';
}

export default function StructurePage({ params }: Props) {
  const projectId = Number(params.projectId);
  const [data, setData] = useState<StructureData | null>(null);
  const [tab, setTab] = useState<Tab>('beats');
  const [view, setView] = useState<'cards' | 'list' | 'timeline'>('cards');
  const [filter, setFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState('');
  const [aiConfigured, setAiConfigured] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [suggestion, setSuggestion] = useState<{ kind: string; result: Record<string, unknown> } | null>(null);
  const [versions, setVersions] = useState<Array<{ id: number; document_type: string; label: string; created_at: string }>>([]);
  const [draggedScene, setDraggedScene] = useState<string | null>(null);
  const [overrideOutline, setOverrideOutline] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([api.getStructure(projectId), api.aiStatus(), api.structureVersions(projectId)])
      .then(([workspace, ai, history]) => {
        if (!active) return;
        setData(workspace);
        setAiConfigured(ai.configured);
        setVersions(history);
        if (workspace.production_type === 'documentary') setTab('documentary');
        else if (workspace.production_type === 'television-series') setTab('series');
      })
      .catch((reason: unknown) => { if (active) setError(errorText(reason)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [projectId]);

  const persist = useCallback(async (value: StructureData) => {
    const changes: Partial<StructureData> = {
      framework: value.framework,
      beats: value.beats,
      beat_alternatives: value.beat_alternatives,
      treatment: value.treatment,
      treatment_alternatives: value.treatment_alternatives,
      scenes: value.scenes,
      seasons: value.seasons,
      episodes: value.episodes,
      selected_episode_id: value.selected_episode_id,
      documentary_items: value.documentary_items,
      consistency_flags: value.consistency_flags,
    };
    setSaving(true);
    try {
      const saved = await api.updateStructure(projectId, changes);
      setData((current) => current ? { ...current, ...saved } : saved);
      setDirty(false);
      setError('');
    } catch (reason) {
      setError(errorText(reason));
    } finally {
      setSaving(false);
    }
  }, [projectId]);

  useEffect(() => {
    if (!dirty || !data?.bible_approved) return;
    const timer = window.setTimeout(() => { void persist(data); }, 650);
    return () => window.clearTimeout(timer);
  }, [data, dirty, persist]);

  const change = useCallback((patch: Partial<StructureData>) => {
    setData((current) => current ? { ...current, ...patch } : current);
    setDirty(true);
  }, []);

  const generate = useCallback(async (kind: 'beats' | 'treatments' | 'scenes' | 'season' | 'documentary' | 'analysis' | 'recommendation') => {
    setBusy(true);
    setError('');
    setSuggestion(null);
    try {
      const response = await api.generateStructure(projectId, kind, data?.selected_episode_id ?? undefined);
      setSuggestion({ kind, result: response.result });
      if (kind === 'beats' && Array.isArray(response.result.alternatives)) {
        change({ beat_alternatives: response.result.alternatives as StructureAlternative[] });
      } else if (kind === 'treatments' && Array.isArray(response.result.alternatives)) {
        change({ treatment_alternatives: response.result.alternatives as StructureAlternative[] });
      }
    } catch (reason) {
      setError(errorText(reason));
    } finally {
      setBusy(false);
    }
  }, [change, data?.selected_episode_id, projectId]);

  const approve = useCallback(async (document: 'beat-sheet' | 'treatment' | 'outline' | 'season' | 'episode', override = false) => {
    setBusy(true);
    setError('');
    try {
      await persist(data!);
      const version = await api.approveStructure(projectId, document, override);
      setVersions((current) => [{
        id: version.version_id,
        document_type: version.document,
        label: `Approved ${version.document}`,
        created_at: version.created_at,
      }, ...current]);
      setData((current) => current ? {
        ...current,
        beat_status: document === 'beat-sheet' ? 'approved' : current.beat_status,
        treatment_status: document === 'treatment' ? 'approved' : current.treatment_status,
        outline_status: document === 'outline' ? 'approved' : current.outline_status,
        seasons: document === 'season' ? (current.seasons ?? []).map((season) => ({ ...season, status: 'approved' })) : current.seasons,
        episodes: document === 'episode' ? (current.episodes ?? []).map((episode) => episode.id === current.selected_episode_id
          ? { ...episode, status: 'structure-complete' }
          : episode) : current.episodes,
      } : current);
      setError('');
    } catch (reason) {
      setError(errorText(reason));
    } finally {
      setBusy(false);
    }
  }, [data, persist, projectId]);

  const beats = data?.beats ?? [];
  const scenes = data?.scenes ?? [];
  const filteredScenes = useMemo(() => scenes.filter((scene) => {
    const query = filter.toLowerCase();
    return !query || [
      scene.location, scene.status, scene.act, scene.characters.join(' '),
      scene.heading, scene.what_happens, scene.beat_id,
    ].some((value) => value?.toLowerCase().includes(query));
  }), [filter, scenes]);
  const durationMinutes = Number(data?.project.duration?.match(/\d+/)?.[0] ?? 100);
  const estimatedSceneRange = `${Math.max(3, Math.round(durationMinutes / 3.5))}-${Math.max(5, Math.round(durationMinutes / 2.2))}`;

  function initializeTemplate(framework: string) {
    const allTitles = templates[framework] ?? templates['three-act'];
    const count = data?.production_type === 'short-film'
      ? Math.min(allTitles.length, Math.max(6, Math.round(durationMinutes / 2)))
      : allTitles.length;
    const titles = count === allTitles.length
      ? allTitles
      : Array.from({ length: count }, (_, index) => allTitles[Math.round(index * (allTitles.length - 1) / Math.max(1, count - 1))]);
    change({
      framework,
      beats: titles.map((title, index, list) => ({
        ...makeBeat(title),
        act: index < list.length * 0.25 ? 'Act One' : index < list.length * 0.75 ? 'Act Two' : 'Act Three',
        start_page: Math.max(1, Math.round((index / list.length) * durationMinutes)),
        end_page: Math.max(2, Math.round(((index + 1) / list.length) * durationMinutes)),
      })),
    });
  }

  async function restoreVersion(id: number) {
    try {
      await api.restoreStructureVersion(projectId, id);
      const [next, history] = await Promise.all([api.getStructure(projectId), api.structureVersions(projectId)]);
      setData(next);
      setVersions(history);
      setDirty(false);
    } catch (reason) { setError(errorText(reason)); }
  }

  async function sendOutline() {
    try {
      await persist(data!);
      try {
        await api.sendOutlineToScreenplay(projectId, false);
      } catch (reason) {
        if (!(reason instanceof Error) || !reason.message.toLowerCase().includes('already contains')) throw reason;
        if (!window.confirm('The screenplay already contains text. Append these scene headings and placeholders without overwriting existing text?')) return;
        await api.sendOutlineToScreenplay(projectId, true);
      }
      window.location.assign(`/projects/${projectId}/screenplay`);
    } catch (reason) { setError(errorText(reason)); }
  }

  function applyBeatAlternative(alternative: StructureAlternative) {
    change({ beats: alternative.beats ?? beats });
    setSuggestion(null);
  }

  function applyTreatmentAlternative(alternative: StructureAlternative) {
    change({ treatment: alternative.text ?? data?.treatment ?? '' });
    setSuggestion(null);
  }

  function splitScene(scene: StructureScene, index: number) {
    const text = scene.what_happens.trim();
    if (!text) return;
    const newline = text.indexOf('\n');
    const splitAt = newline > 0 ? newline : Math.max(1, Math.floor(text.length / 2));
    const second = makeScene();
    second.what_happens = text.slice(splitAt).trim();
    change({
      scenes: [
        ...scenes.slice(0, index),
        { ...scene, what_happens: text.slice(0, splitAt).trim() },
        second,
        ...scenes.slice(index + 1),
      ].map((item, position) => ({ ...item, scene_number: position + 1 })),
    });
  }

  function moveEpisode(index: number, offset: -1 | 1) {
    const episodes = [...(data?.episodes ?? [])];
    const target = index + offset;
    if (target < 0 || target >= episodes.length) return;
    [episodes[index], episodes[target]] = [episodes[target], episodes[index]];
    const counters = new Map<number, number>();
    change({
      episodes: episodes.map((episode) => {
        const seasonNumber = Number(episode.season_number ?? 1);
        const number = (counters.get(seasonNumber) ?? 0) + 1;
        counters.set(seasonNumber, number);
        return { ...episode, number };
      }),
    });
  }

  function reorderScene(event: DragEvent<HTMLElement>, targetId: string) {
    event.preventDefault();
    const sourceId = draggedScene;
    if (!sourceId || sourceId === targetId) return;
    const next = [...scenes];
    const from = next.findIndex((scene) => scene.id === sourceId);
    const to = next.findIndex((scene) => scene.id === targetId);
    if (from < 0 || to < 0) return;
    const [item] = next.splice(from, 1);
    next.splice(to, 0, item);
    change({ scenes: next.map((scene, index) => ({ ...scene, scene_number: index + 1 })) });
    setDraggedScene(null);
  }

  if (loading) return <main className={styles.page}><p>Loading Structure…</p></main>;
  if (error && !data) return <main className={styles.page}><p role="alert">{error}</p></main>;
  if (!data) return null;

  if (!data.bible_approved) {
    return (
      <main className={styles.page}>
        <p className={styles.eyebrow}>Stage Two · Structure</p>
        <section className={styles.panel}>
          <h1>Approve your Story Bible first</h1>
          <p>Structure uses a specific approved Stage One Story Bible version as its canon reference. Your project is unchanged until you approve one.</p>
          <Link className={styles.primary} href={`/projects/${projectId}/story`}>Go to Stage One approval</Link>
        </section>
      </main>
    );
  }

  const isTV = data.production_type === 'television-series';
  const isDoc = data.production_type === 'documentary';
  const tabs: Array<{ id: Tab; label: string }> = isDoc
    ? [{ id: 'documentary', label: 'Documentary structure' }]
    : isTV
      ? [{ id: 'series', label: 'Series & seasons' }, { id: 'episode', label: 'Episode development' }]
      : [{ id: 'beats', label: 'Beat Sheet' }, { id: 'treatment', label: 'Treatment' }, { id: 'outline', label: 'Scene Outline' }];
  const activeEpisode = data.episodes?.find((episode) => episode.id === data.selected_episode_id) as
    | (Record<string, unknown> & { id: string; title: string; status: string; structure?: Record<string, unknown> })
    | undefined;
  const scenesForTab = isTV && activeEpisode?.structure?.scenes
    ? activeEpisode.structure.scenes as StructureScene[]
    : scenes;

  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <div>
          <p className={styles.eyebrow}>Stage Two · Structure</p>
          <h1>{data.project.title}</h1>
          <p>Build and approve the story architecture before drafting.</p>
        </div>
        <div className={styles.headerActions}>
          <Link className={styles.secondary} href={`/projects/${projectId}/story`}>Stage One</Link>
          <span className={styles.saveState}>{saving ? 'Saving…' : dirty ? 'Unsaved changes' : 'Saved'}</span>
        </div>
      </header>
      {error && <p className={styles.error} role="alert">{error}</p>}
      {data.needs_review && <p className={styles.warning} role="status">Needs review: {(data.needs_review_documents ?? []).join(', ') || 'structure documents'} may no longer match their approved references.</p>}

      <section className={styles.progress} aria-label="Stage Two progress">
        {(isDoc
          ? [
            ['Documentary items', `${data.documentary_items?.length ?? 0} tracked`],
            ['Verification', `${(data.documentary_items as DocItem[] | undefined ?? []).filter((item) => item.status === 'Needs Verification').length} need research`],
            ['Sequences', `${(data.documentary_items as DocItem[] | undefined ?? []).filter((item) => item.type === 'sequence').length} planned`],
          ]
          : isTV
            ? [
              ['Series', `${data.seasons?.filter((season) => season.status === 'approved').length ?? 0} seasons approved`],
              ['Episodes', `${data.episodes?.length ?? 0} episodes`],
              ['Selected episode', activeEpisode?.status ?? 'not started'],
            ]
            : ['Beat Sheet', 'Treatment', 'Outline'].map((name, index) => {
              const status = [data.beat_status, data.treatment_status, data.outline_status][index] ?? 'not-started';
              const documentId = ['beat-sheet', 'treatment', 'outline'][index];
              return [name, `${status}${data.needs_review_documents?.includes(documentId) ? ' · Needs review' : ''}`];
            })
        ).map(([name, status]) => <span key={name}><b>{name}</b><small>{status}</small></span>)}
      </section>

      <nav className={styles.tabs} aria-label="Structure documents">
        {tabs.map((item) => <button key={item.id} className={tab === item.id ? styles.activeTab : ''} onClick={() => setTab(item.id)}>{item.label}</button>)}
      </nav>

      {!isTV && !isDoc && tab === 'beats' && (
        <section className={styles.workspace}>
          <div className={styles.toolbar}>
            <label>Framework
              <select value={data.framework ?? ''} onChange={(event) => {
                const framework = event.target.value;
                if (!beats.length || window.confirm('Replace the current beats with this framework template?')) initializeTemplate(framework);
                else change({ framework });
              }}>
                <option value="">Choose a framework</option>
                {(data.frameworks ?? []).map((framework) => <option key={framework.id} value={framework.id}>{framework.name}</option>)}
              </select>
            </label>
            <button className={styles.secondary} disabled={!aiConfigured || busy} onClick={() => void generate('recommendation')}>Recommend a framework</button>
            <button className={styles.secondary} disabled={!aiConfigured || busy} onClick={() => void generate('beats')}>{busy ? 'Generating…' : 'Generate 3 alternative beat sheets'}</button>
            <button className={styles.primary} disabled={busy || !beats.length} onClick={() => void approve('beat-sheet')}>Approve beat sheet</button>
          </div>
          <p className={styles.helper}>Target: {data.project.duration || 'duration not set'} · approximately {durationMinutes} pages · short-film scene range: {estimatedSceneRange}</p>
          <p className={styles.helper}>{data.frameworks?.find((item) => item.id === data.framework)?.description}</p>
          <div className={styles.structureBar} aria-label="Beat placement on runtime">
            {beats.map((beat, index) => <span key={beat.id} style={{ flex: Math.max(1, (beat.end_page ?? index + 2) - (beat.start_page ?? index + 1)) }} title={`${beat.title}: pages ${beat.start_page ?? '—'}–${beat.end_page ?? '—'}`} />)}
          </div>
          {suggestion?.kind === 'recommendation' && <article className={styles.suggestion}><b>Suggestion</b><p>Recommended framework: {String(suggestion.result.framework ?? 'Not specified')}</p><p>{String(suggestion.result.reasoning ?? '')}</p><button className={styles.secondary} onClick={() => { const choice = String(suggestion.result.framework ?? 'three-act'); const found = data.frameworks?.find((item) => item.id === choice || item.name === choice); if (found) initializeTemplate(found.id); setSuggestion(null); }}>Use recommendation</button><button className={styles.quiet} onClick={() => setSuggestion(null)}>Dismiss</button></article>}
          {suggestion?.kind === 'beats' && <div className={styles.alternatives}><h2>Suggestions · three dramatic approaches</h2>{(suggestion.result.alternatives as StructureAlternative[] | undefined)?.map((alternative, index) => <article className={styles.suggestion} key={index}><b>Suggestion {index + 1}</b><h3>{alternative.direction}</h3><p><strong>Trade-off:</strong> {alternative.tradeoff}</p><button className={styles.secondary} onClick={() => applyBeatAlternative(alternative)}>Use as base</button><div className={styles.copyList}>{alternative.beats?.map((beat) => <button key={beat.id} onClick={() => change({ beats: [...beats.filter((item) => item.title !== beat.title), beat] })}>Copy “{beat.title}”</button>)}</div></article>)}</div>}
          <div className={styles.beatList}>
            {beats.map((beat, index) => <article className={styles.beat} key={beat.id}>
              <div className={styles.beatHead}><span>{index + 1}</span><input aria-label="Beat title" value={beat.title} onChange={(event) => change({ beats: beats.map((item) => item.id === beat.id ? { ...item, title: event.target.value } : item) })} /><button title="Move up" disabled={!index} onClick={() => change({ beats: beats.map((item, i) => i === index - 1 ? beats[index] : i === index ? beats[index - 1] : item) })}>↑</button><button title="Move down" disabled={index === beats.length - 1} onClick={() => change({ beats: beats.map((item, i) => i === index + 1 ? beats[index] : i === index ? beats[index + 1] : item) })}>↓</button><button className={styles.quiet} onClick={() => change({ beats: beats.filter((item) => item.id !== beat.id) })}>Remove</button></div>
              <textarea aria-label="Beat description" placeholder="What changes in this beat?" value={beat.description} onChange={(event) => change({ beats: beats.map((item) => item.id === beat.id ? { ...item, description: event.target.value } : item) })} />
              <div className={styles.inline}><input aria-label="Act or section" value={beat.act} onChange={(event) => change({ beats: beats.map((item) => item.id === beat.id ? { ...item, act: event.target.value } : item) })} /><label>Pages <input type="number" min="1" value={beat.start_page ?? ''} onChange={(event) => change({ beats: beats.map((item) => item.id === beat.id ? { ...item, start_page: Number(event.target.value) || undefined } : item) })} />–<input type="number" min="1" value={beat.end_page ?? ''} onChange={(event) => change({ beats: beats.map((item) => item.id === beat.id ? { ...item, end_page: Number(event.target.value) || undefined } : item) })} /></label></div>
            </article>)}
          </div>
          <button className={styles.secondary} onClick={() => change({ beats: [...beats, makeBeat()] })}>Add beat</button>
        </section>
      )}

      {!isTV && !isDoc && tab === 'treatment' && (
        <section className={styles.workspace}>
          <div className={styles.toolbar}><p>Present-tense prose · {data.treatment?.trim().split(/\s+/).filter(Boolean).length ?? 0} words · feature target about 3–10 pages</p><button className={styles.secondary} disabled={!aiConfigured || busy || data.beat_status !== 'approved'} onClick={() => void generate('treatments')}>Generate 3 treatments</button><button className={styles.primary} disabled={busy || data.beat_status !== 'approved'} onClick={() => void approve('treatment')}>Approve treatment</button></div>
          {data.beat_status !== 'approved' && <p className={styles.warning}>Approve a beat sheet before developing the treatment.</p>}
          {suggestion?.kind === 'treatments' && <div className={styles.alternatives}><h2>Suggestions · treatment alternatives</h2>{(suggestion.result.alternatives as StructureAlternative[] | undefined)?.map((alternative, index) => <article className={styles.suggestion} key={index}><b>Suggestion {index + 1}</b><h3>{alternative.direction}</h3><p><strong>Trade-off:</strong> {alternative.tradeoff}</p>{data.beat_alternatives?.[alternative.beat_index ?? index] && <p>Paired beat approach: {data.beat_alternatives[alternative.beat_index ?? index].direction}</p>}<div className={styles.treatmentText}>{alternative.text}</div><button className={styles.secondary} onClick={() => applyTreatmentAlternative(alternative)}>Use as draft</button><button className={styles.quiet} onClick={() => { const text = window.getSelection()?.toString(); if (text) change({ treatment: `${data.treatment ?? ''}\n\n${text}` }); }}>Insert selected passage</button></article>)}</div>}
          <label className={styles.fieldLabel}>Treatment draft<textarea className={styles.treatment} value={data.treatment ?? ''} onChange={(event) => change({ treatment: event.target.value })} placeholder="Write the complete story in present tense, including its ending." /></label>
          <button className={styles.secondary} disabled={!aiConfigured || busy} onClick={() => void generate('analysis')}>Evaluate treatment</button>
          {suggestion?.kind === 'analysis' && <article className={styles.suggestion}><b>Suggestion · review</b><pre>{JSON.stringify(suggestion.result, null, 2)}</pre><button className={styles.quiet} onClick={() => setSuggestion(null)}>Dismiss</button></article>}
        </section>
      )}

      {!isTV && !isDoc && tab === 'outline' && (
        <section className={styles.workspace}>
          <div className={styles.toolbar}><p>Target scene count: {estimatedSceneRange} for this runtime.</p><button className={styles.secondary} disabled={!aiConfigured || busy} onClick={() => void generate('scenes')}>Suggest scene outline</button><button className={styles.primary} disabled={busy || ((data.beat_status !== 'approved' || data.treatment_status !== 'approved') && !overrideOutline)} onClick={() => void approve('outline', overrideOutline)}>Approve outline</button></div>
          {(data.beat_status !== 'approved' || data.treatment_status !== 'approved') && <label className={styles.warning}><input type="checkbox" checked={overrideOutline} onChange={(event) => setOverrideOutline(event.target.checked)} /> Override the beat sheet and treatment approval gate</label>}
          <div className={styles.toolbar}><div className={styles.switches}>{(['cards', 'list', 'timeline'] as const).map((item) => <button className={view === item ? styles.selected : styles.secondary} key={item} onClick={() => setView(item)}>{item}</button>)}</div><input aria-label="Filter scenes by character, location, act, status or beat" placeholder="Filter scenes…" value={filter} onChange={(event) => setFilter(event.target.value)} /><button className={styles.secondary} onClick={() => change({ scenes: [...scenes, makeScene()] })}>Add scene</button></div>
          {suggestion?.kind === 'scenes' && <article className={styles.suggestion}><b>Suggestion · proposed outline</b><p>{(suggestion.result.scenes as StructureScene[] | undefined)?.length ?? 0} scene cards proposed.</p><button className={styles.secondary} onClick={() => change({ scenes: suggestion.result.scenes as StructureScene[] ?? [] })}>Use as draft</button><button className={styles.quiet} onClick={() => setSuggestion(null)}>Dismiss</button><pre>{JSON.stringify(suggestion.result.scenes, null, 2)}</pre></article>}
          <div className={view === 'cards' ? styles.sceneBoard : view === 'timeline' ? styles.timeline : styles.sceneList}>
            {filteredScenes.map((scene, index) => <article key={scene.id} className={styles.sceneCard} draggable onDragStart={() => setDraggedScene(scene.id)} onDragOver={(event) => event.preventDefault()} onDrop={(event) => reorderScene(event, scene.id)}>
              <header><span>Scene {index + 1}</span><select aria-label="Scene status" value={scene.status} onChange={(event) => change({ scenes: scenes.map((item) => item.id === scene.id ? { ...item, status: event.target.value as StructureScene['status'] } : item) })}><option>idea</option><option>outlined</option><option>approved</option></select><button className={styles.quiet} onClick={() => change({ scenes: scenes.filter((item) => item.id !== scene.id).map((item, i) => ({ ...item, scene_number: i + 1 })) })}>Delete</button></header>
              <div className={styles.inline}><select aria-label="Scene heading" value={scene.heading} onChange={(event) => change({ scenes: scenes.map((item) => item.id === scene.id ? { ...item, heading: event.target.value } : item) })}><option>INT.</option><option>EXT.</option><option>INT./EXT.</option></select><input aria-label="Scene location" placeholder="Location" value={scene.location} onChange={(event) => change({ scenes: scenes.map((item) => item.id === scene.id ? { ...item, location: event.target.value } : item) })}/><input aria-label="Time of day" placeholder="DAY" value={scene.time} onChange={(event) => change({ scenes: scenes.map((item) => item.id === scene.id ? { ...item, time: event.target.value } : item) })}/></div>
              <label>Characters <select aria-label="Characters present" multiple value={scene.characters} onChange={(event) => change({ scenes: scenes.map((item) => item.id === scene.id ? { ...item, characters: Array.from(event.target.selectedOptions, (option) => option.value) } : item) })}>{(data.characters ?? []).map((character) => <option key={character.id} value={character.name}>{character.name}</option>)}</select></label>
              <textarea aria-label="What happens" placeholder="What happens in this scene?" value={scene.what_happens} onChange={(event) => change({ scenes: scenes.map((item) => item.id === scene.id ? { ...item, what_happens: event.target.value } : item) })}/>
              <details><summary>Scene development fields</summary>{([
                ['objective', 'Objective'], ['conflict', 'Conflict'], ['emotional_development', 'Emotional development'],
                ['information_revealed', 'Information revealed'], ['story_change', 'How the story changes'],
                ['connection_next', 'Connection to next scene'],
              ] as const).map(([field, label]) => <label key={field}>{label}<textarea value={scene[field]} onChange={(event) => change({ scenes: scenes.map((item) => item.id === scene.id ? { ...item, [field]: event.target.value } : item) })}/></label>)}</details>
              <div className={styles.inline}><label>Act <input value={scene.act ?? ''} onChange={(event) => change({ scenes: scenes.map((item) => item.id === scene.id ? { ...item, act: event.target.value } : item) })}/></label><label>Linked beat <select value={scene.beat_id ?? ''} onChange={(event) => change({ scenes: scenes.map((item) => item.id === scene.id ? { ...item, beat_id: event.target.value || null } : item) })}><option value="">None</option>{beats.map((beat) => <option key={beat.id} value={beat.id}>{beat.title}</option>)}</select></label><button className={styles.quiet} onClick={() => change({ scenes: [...scenes.slice(0, index + 1), { ...scene, id: crypto.randomUUID(), screenplay_element_id: undefined }, ...scenes.slice(index + 1)] })}>Duplicate</button><button className={styles.quiet} onClick={() => splitScene(scene, index)}>Split</button><button className={styles.quiet} disabled={index === scenes.length - 1} onClick={() => { const next = [...scenes]; const merged = { ...next[index], what_happens: `${next[index].what_happens}\n${next[index + 1].what_happens}` }; next.splice(index, 2, merged); change({ scenes: next }); }}>Merge next</button></div>
            </article>)}
          </div>
          <div className={styles.toolbar}><button className={styles.secondary} disabled={!aiConfigured || busy} onClick={() => void generate('analysis')}>Analyze outline</button><button className={styles.secondary} disabled={data.outline_status !== 'approved'} onClick={() => void sendOutline()}>Send approved outline to screenplay</button><Link className={styles.secondary} href={`/projects/${projectId}/screenplay`}>Open screenplay</Link></div>
          {suggestion?.kind === 'analysis' && <article className={styles.suggestion}><b>Suggestion · outline analysis</b>{(suggestion.result.flags as Array<Record<string, string>> | undefined)?.map((flag, index) => <p key={index}>{flag.description}<button className={styles.quiet} onClick={() => change({ consistency_flags: [...(data.consistency_flags ?? []), { ...flag, status: 'dismissed' }] })}>Dismiss flag</button></p>)}<button className={styles.quiet} onClick={() => setSuggestion(null)}>Close</button></article>}
          {data.outline_status === 'approved' && <p className={styles.helper}>Outline summary: {scenes.length} scenes · {scenes.length} estimated pages · {new Set(scenes.map((scene) => scene.location).filter(Boolean)).size} locations · {new Set(scenes.flatMap((scene) => scene.characters)).size} characters.</p>}
        </section>
      )}

      {isTV && tab === 'series' && (
        <section className={styles.workspace}>
          <div className={styles.toolbar}><p>Develop season arcs before episodes. Episode outlines are never generated in bulk.</p><button className={styles.secondary} disabled={!aiConfigured || busy} onClick={() => void generate('season')}>Suggest season structure</button><button className={styles.primary} disabled={busy || !data.seasons?.length} onClick={() => void approve('season')}>Approve seasons</button></div>
          {suggestion?.kind === 'season' && <article className={styles.suggestion}><b>Suggestion · series structure</b><pre>{JSON.stringify(suggestion.result.seasons, null, 2)}</pre><button className={styles.secondary} onClick={() => { change({ seasons: suggestion.result.seasons as Array<Record<string, unknown>> ?? [] }); setSuggestion(null); }}>Use season proposal</button><button className={styles.quiet} onClick={() => setSuggestion(null)}>Dismiss</button></article>}
          {(data.seasons ?? []).map((season, index) => <article className={styles.beat} key={String(season.id ?? index)}><h2>Season {String(season.number ?? index + 1)} <small>{String(season.status ?? 'idea')}</small></h2>{(['theme', 'logline', 'synopsis', 'central_conflict', 'character_developments', 'opening', 'finale', 'next_season_link'] as const).map((key) => <label key={key}>{key.replaceAll('_', ' ')}<textarea value={String(season[key] ?? '')} onChange={(event) => change({ seasons: (data.seasons ?? []).map((item, i) => i === index ? { ...item, [key]: event.target.value } : item) })}/></label>)}</article>)}
          <button className={styles.secondary} onClick={() => change({ seasons: [...(data.seasons ?? []), { id: crypto.randomUUID(), number: (data.seasons?.length ?? 0) + 1, status: 'idea', theme: '', logline: '', synopsis: '', central_conflict: '', character_developments: '', opening: '', turning_points: [], finale: '', next_season_link: '' }] })}>Add season</button>
          <div className={styles.episodeList}><h2>Episodes</h2>{(data.episodes ?? []).map((episode, index) => {
            const firstIncomplete = (data.episodes ?? []).findIndex((item) => item.status !== 'structure-complete');
            const blockedByEarlier = firstIncomplete >= 0 && index > firstIncomplete;
            return <article key={String(episode.id)}><button className={styles.secondary} disabled={blockedByEarlier} onClick={() => { change({ selected_episode_id: String(episode.id) }); setTab('episode'); }}>Develop S{String(episode.season_number ?? 1)}E{String(episode.number ?? index + 1)} · {String(episode.title || 'Untitled episode')}</button><span>{String(episode.status ?? 'idea')}</span><button className={styles.quiet} disabled={index === 0} onClick={() => moveEpisode(index, -1)}>↑</button><button className={styles.quiet} disabled={index === (data.episodes ?? []).length - 1} onClick={() => moveEpisode(index, 1)}>↓</button><button className={styles.quiet} onClick={() => change({ episodes: (data.episodes ?? []).filter((_, i) => i !== index) })}>Remove</button></article>;
          })}</div>
          <button className={styles.secondary} disabled={!(data.seasons ?? []).some((season) => season.status === 'approved')} onClick={() => {
            const episodes = data.episodes ?? [];
            const seasonNumber = Number(data.seasons?.[Math.max(0, (data.seasons?.length ?? 1) - 1)]?.number ?? data.seasons?.length ?? 1);
            const number = episodes.filter((episode) => Number(episode.season_number ?? 1) === seasonNumber).length + 1;
            change({ episodes: [...episodes, { id: crypto.randomUUID(), season_number: seasonNumber, number, title: '', logline: '', theme: '', synopsis: '', main_conflict: '', character_focus: '', opening: '', developments: '', climax: '', ending: '', status: 'idea', structure: { beats: [], treatment: '', scenes: [] } }] });
          }}>Add episode</button>
        </section>
      )}

      {isTV && tab === 'episode' && (
        <section className={styles.workspace}>
          {!activeEpisode ? <p>Select an episode to develop from the Series &amp; seasons tab. Only the selected episode can be structured.</p> : <>
            <div className={styles.toolbar}><h2>Episode {String(activeEpisode.number ?? '')}: {activeEpisode.title || 'Untitled'}</h2><button className={styles.primary} onClick={() => void approve('episode')}>Mark episode structure complete</button></div>
            {(['title', 'logline', 'theme', 'synopsis', 'main_conflict', 'character_focus', 'opening', 'developments', 'climax', 'ending'] as const).map((key) => <label className={styles.fieldLabel} key={key}>{key.replaceAll('_', ' ')}<textarea value={String(activeEpisode[key] ?? '')} onChange={(event) => change({ episodes: (data.episodes ?? []).map((episode) => episode.id === activeEpisode.id ? { ...episode, [key]: event.target.value } : episode) })}/></label>)}
            <p className={styles.helper}>Selected episode only. Develop its beat sheet, optional short treatment, and scene outline here; other episodes remain unchanged.</p>
            <label className={styles.fieldLabel}>Episode beat sheet<textarea value={String(activeEpisode.structure?.beats ?? '')} onChange={(event) => change({ episodes: (data.episodes ?? []).map((episode) => episode.id === activeEpisode.id ? { ...episode, structure: { ...activeEpisode.structure, beats: event.target.value } } : episode) })}/></label>
            <label className={styles.fieldLabel}>Optional short treatment<textarea value={String(activeEpisode.structure?.treatment ?? '')} onChange={(event) => change({ episodes: (data.episodes ?? []).map((episode) => episode.id === activeEpisode.id ? { ...episode, structure: { ...activeEpisode.structure, treatment: event.target.value } } : episode) })}/></label>
            <button className={styles.secondary} disabled={!aiConfigured || busy} onClick={() => void generate('scenes')}>Suggest selected episode scenes</button>
            {suggestion?.kind === 'scenes' && <article className={styles.suggestion}><b>Suggestion · selected episode scene outline</b><pre>{JSON.stringify(suggestion.result.scenes, null, 2)}</pre><button className={styles.secondary} onClick={() => change({ episodes: (data.episodes ?? []).map((episode) => episode.id === activeEpisode.id ? { ...episode, structure: { ...activeEpisode.structure, scenes: JSON.stringify(suggestion.result.scenes ?? [], null, 2) } } : episode) })}>Use as episode draft</button><button className={styles.quiet} onClick={() => setSuggestion(null)}>Dismiss</button></article>}
            <label className={styles.fieldLabel}>Episode scene outline<textarea value={String(activeEpisode.structure?.scenes ?? '')} onChange={(event) => change({ episodes: (data.episodes ?? []).map((episode) => episode.id === activeEpisode.id ? { ...episode, structure: { ...activeEpisode.structure, scenes: event.target.value } } : episode) })}/></label>
          </>}
        </section>
      )}

      {isDoc && (
        <section className={styles.workspace}>
          <div className={styles.toolbar}><p>Documentary structure tracks evidence, interview material, and proposed narration separately. AI suggestions must not invent facts or quotations.</p><button className={styles.secondary} disabled={!aiConfigured || busy} onClick={() => void generate('documentary')}>Suggest research &amp; sequence plan</button></div>
          {suggestion?.kind === 'documentary' && <article className={styles.suggestion}><b>Suggestion · verify all proposed items</b><pre>{JSON.stringify(suggestion.result.items, null, 2)}</pre><button className={styles.secondary} onClick={() => { const items = suggestion.result.items as DocItem[] | undefined; if (items) change({ documentary_items: [...(data.documentary_items ?? []), ...items.map((item) => ({ ...item, id: item.id || crypto.randomUUID() }))] }); setSuggestion(null); }}>Add as proposals</button><button className={styles.quiet} onClick={() => setSuggestion(null)}>Dismiss</button></article>}
          {(data.documentary_items as DocItem[] | undefined ?? []).map((item, index, items) => <article className={styles.beat} key={item.id}>
            <div className={styles.inline}><select aria-label="Documentary item type" value={item.type} onChange={(event) => change({ documentary_items: items.map((record, i) => i === index ? { ...record, type: event.target.value } : record) })}>{['chapter', 'research', 'interview', 'evidence', 'archive', 'location', 'narration', 'sequence'].map((type) => <option key={type}>{type}</option>)}</select><select aria-label="Documentary status" value={item.status} onChange={(event) => change({ documentary_items: items.map((record, i) => i === index ? { ...record, status: event.target.value } : record) })}>{docStatuses.map((status) => <option key={status}>{status}</option>)}</select><button className={styles.quiet} onClick={() => change({ documentary_items: items.filter((_, i) => i !== index) })}>Remove</button></div>
            <input aria-label="Documentary item title" placeholder="Title" value={item.title} onChange={(event) => change({ documentary_items: items.map((record, i) => i === index ? { ...record, title: event.target.value } : record) })}/><textarea aria-label="Documentary item notes" placeholder="Known details or research needed (do not enter unverified claims as fact)" value={item.description} onChange={(event) => change({ documentary_items: items.map((record, i) => i === index ? { ...record, description: event.target.value } : record) })}/><input aria-label="Source reference" placeholder="Source reference" value={item.source_reference ?? ''} onChange={(event) => change({ documentary_items: items.map((record, i) => i === index ? { ...record, source_reference: event.target.value } : record) })}/>{item.type === 'sequence' && <textarea aria-label="Footage required" placeholder="Footage required" value={item.footage_required ?? ''} onChange={(event) => change({ documentary_items: items.map((record, i) => i === index ? { ...record, footage_required: event.target.value } : record) })}/>}
          </article>)}
          <button className={styles.secondary} onClick={() => change({ documentary_items: [...(data.documentary_items as DocItem[] | undefined ?? []), makeDocItem()] })}>Add documentary item</button>
        </section>
      )}

      {!aiConfigured && <p className={styles.notice}>AI not configured. Manual Structure editing, templates, and approvals are available.</p>}
      {versions.length > 0 && <details className={styles.history}><summary>Approved versions</summary>{versions.map((version) => <p key={version.id}><span>{version.label} · {new Date(version.created_at).toLocaleString()}</span><button className={styles.quiet} onClick={() => void restoreVersion(version.id)}>Restore</button></p>)}</details>}
      {busy && <p role="status" className={styles.notice}>Preparing a suggestion…</p>}
      {isTV && activeEpisode && !data.selected_episode_id && <p className={styles.error}>No episode selected.</p>}
    </main>
  );
}
