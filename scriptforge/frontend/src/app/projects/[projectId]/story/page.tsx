'use client';

import Link from 'next/link';
import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { api, Character, CharacterInput, CharacterLink, Project, StoryDocument, StorySections } from '@/lib/api';

type Tab = { id: string; label: string; hint: string };
type DocStatus = 'Confirmed' | 'Interview Material' | 'Needs Verification';
type DocItem = { text: string; status: DocStatus };

const settingFields: Array<[string, string, string]> = [
  ['country', 'Country', 'Country, nation, or territory'],
  ['region', 'Region', 'Province, state, or wider area'],
  ['community', 'City or community', 'City, village, or community'],
  ['period', 'Year or period', 'Specific year or historical era'],
  ['culture', 'Culture', 'Relevant cultural context and practices'],
  ['language', 'Language', 'Languages and dialects spoken'],
  ['religion_beliefs', 'Religion or belief systems', 'Beliefs relevant to the story'],
  ['social_structures', 'Social structures', 'Family, class, kinship, or community structures'],
  ['political_environment', 'Political environment', 'Local and national political context'],
  ['economic_conditions', 'Economic conditions', 'Work, resources, and economic context'],
  ['traditional_practices', 'Traditional practices', 'Practices important to the community'],
  ['technology', 'Technology available in the period', 'Keep technology consistent with the setting and year'],
];

const characterFields: Array<[keyof CharacterInput, string, boolean]> = [
  ['name', 'Name', false],
  ['age', 'Age', false],
  ['occupation', 'Occupation', false],
  ['social_position', 'Social position', false],
  ['personality', 'Personality', true],
  ['background', 'Background', true],
  ['goal', 'External goal', true],
  ['internal_need', 'Internal need', true],
  ['fear', 'Greatest fear', true],
  ['weakness', 'Greatest weakness', true],
  ['strengths', 'Strengths', true],
  ['motivations', 'Motivations', true],
  ['secrets', 'Secrets', true],
  ['relationships', 'Relationships / links to other characters', true],
  ['arc', 'Character arc', true],
  ['conflict', 'Conflict', true],
  ['character_function', 'Story function', false],
];

const emptyCharacter: CharacterInput = {
  name: '', age: '', role: '', occupation: '', personality: '', social_position: '', background: '',
  goal: '', internal_need: '', fear: '', weakness: '', strengths: '', motivations: '', secrets: '',
  relationships: '', arc: '', conflict: '', character_function: '',
};

const docStatuses: DocStatus[] = ['Confirmed', 'Interview Material', 'Needs Verification'];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function getValue(source: Record<string, unknown>, path: string): unknown {
  return path.split('.').reduce<unknown>((current, key) => isRecord(current) ? current[key] : undefined, source);
}

function getText(source: Record<string, unknown>, path: string): string {
  const value = getValue(source, path);
  if (typeof value === 'string') return value;
  if (isRecord(value) && typeof value.text === 'string') return value.text;
  return '';
}

function updateAtPath(source: StorySections, path: string, value: string): StorySections {
  const keys = path.split('.');
  const updated = structuredClone(source) as Record<string, unknown>;
  let cursor = updated;
  for (const key of keys.slice(0, -1)) {
    if (!isRecord(cursor[key])) cursor[key] = {};
    cursor = cursor[key] as Record<string, unknown>;
  }
  const field = keys[keys.length - 1];
  if (isRecord(cursor[field]) && 'text' in cursor[field]) {
    cursor[field] = { ...cursor[field], text: value };
  } else {
    cursor[field] = value;
  }
  return updated as StorySections;
}

function setDocumentItems(source: StorySections, path: string, items: DocItem[]): StorySections {
  const keys = path.split('.');
  const updated = structuredClone(source) as Record<string, unknown>;
  let cursor = updated;
  for (const key of keys.slice(0, -1)) {
    if (!isRecord(cursor[key])) cursor[key] = {};
    cursor = cursor[key] as Record<string, unknown>;
  }
  cursor[keys[keys.length - 1]] = items;
  return updated as StorySections;
}

function getDocumentItems(source: StorySections, path: string): DocItem[] {
  const current = getValue(source, path);
  return Array.isArray(current)
    ? current.filter(isRecord).map((item) => ({
      text: typeof item.text === 'string' ? item.text : '',
      status: docStatuses.includes(item.status as DocStatus) ? item.status as DocStatus : 'Needs Verification',
    }))
    : [];
}

function normalizeDocumentSections(sections: StorySections): StorySections {
  const current = isRecord(sections.documentary) ? sections.documentary : {};
  const output: Record<string, unknown> = { ...sections, documentary: { ...current } };
  const documentary = output.documentary as Record<string, unknown>;
  for (const field of ['subject', 'central_question', 'thesis', 'research_direction']) {
    const value = documentary[field];
    if (typeof value === 'string') documentary[field] = { text: value, status: 'Needs Verification' };
  }
  for (const field of ['interview_subjects', 'evidence_sources', 'archival_materials']) {
    if (!Array.isArray(documentary[field])) documentary[field] = [];
  }
  return output as StorySections;
}

function text(value: unknown): string {
  if (typeof value === 'string') return value;
  if (typeof value === 'number') return String(value);
  return '';
}

function CharacterEditor({
  value,
  onChange,
  onCancel,
  saving,
  isNew = false,
}: {
  value: CharacterInput;
  onChange: (field: keyof CharacterInput, next: string) => void;
  onCancel?: () => void;
  saving: boolean;
  isNew?: boolean;
}) {
  return (
    <form className="project-form character-editor" onSubmit={(event) => event.preventDefault()}>
      <div className="form-grid character-fields">
        {characterFields.map(([field, label, multiline]) => (
          <label className={multiline ? 'span-two' : ''} key={field}>
            {label}
            {multiline ? (
              <textarea rows={field === 'background' || field === 'relationships' ? 3 : 2} value={value[field] ?? ''} onChange={(event) => onChange(field, event.target.value)} />
            ) : (
              <input required={field === 'name'} value={value[field] ?? ''} onChange={(event) => onChange(field, event.target.value)} />
            )}
          </label>
        ))}
      </div>
      <div className="actions-row">
        <span className="muted-copy" role="status">{saving ? 'Saving character…' : 'Character fields autosave as you write.'}</span>
        {onCancel && <button type="button" className="text-button" onClick={onCancel} disabled={isNew && saving}>{isNew ? 'Cancel' : 'Done'}</button>}
      </div>
    </form>
  );
}

export default function StoryPage({ params }: { params: { projectId: string } }) {
  const projectId = Number(params.projectId);
  const [project, setProject] = useState<Project | null>(null);
  const [story, setStory] = useState<StoryDocument | null>(null);
  const [sections, setSections] = useState<StorySections | null>(null);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [characterLinks, setCharacterLinks] = useState<CharacterLink[]>([]);
  const [sourceCharacterId, setSourceCharacterId] = useState('');
  const [targetCharacterId, setTargetCharacterId] = useState('');
  const [relationshipLabel, setRelationshipLabel] = useState('');
  const [savingLink, setSavingLink] = useState(false);
  const [tab, setTab] = useState('logline');
  const [versions, setVersions] = useState<Array<{
    version: number;
    sections: StorySections;
    characters: Character[];
    character_links: Array<{ source_character_id: number; target_character_id: number; relationship: string }>;
    created_at: string;
  }>>([]);
  const [showVersions, setShowVersions] = useState(false);
  const [loading, setLoading] = useState(true);
  const [savingCharacter, setSavingCharacter] = useState(false);
  const [characterDraft, setCharacterDraft] = useState<CharacterInput>(emptyCharacter);
  const [editingCharacter, setEditingCharacter] = useState<number | null>(null);
  const [editingDraft, setEditingDraft] = useState<CharacterInput>(emptyCharacter);
  const [characterFormOpen, setCharacterFormOpen] = useState(false);
  const [approving, setApproving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [saveState, setSaveState] = useState<'saved' | 'saving' | 'error'>('saved');
  const savedDocument = useRef('');
  const activeCharacterDraft = useRef<CharacterInput>(emptyCharacter);
  const activeCharacterId = useRef<number | null>(null);
  const characterSaveTimer = useRef<number | null>(null);
  const characterSaveInProgress = useRef(false);
  const characterSavePending = useRef(false);

  const documentType = project?.production_type ?? 'feature-film';
  const tabs: Tab[] = useMemo(() => {
    const common: Tab[] = [{ id: 'logline', label: 'Logline', hint: 'The story in one or two sentences' }];
    if (documentType !== 'television-series') {
      common.push({ id: 'premise', label: 'Premise & Theme', hint: 'What the story explores' });
    }
    if (documentType === 'documentary') {
      common.push({ id: 'documentary', label: 'Documentary Development', hint: 'Subject, inquiry, research, evidence' });
    } else {
      if (documentType === 'television-series') common.push({ id: 'series', label: 'Series Development', hint: 'The series engine and season arc' });
      common.push({ id: 'characters', label: 'Characters', hint: 'People, wants, needs, and conflict' });
      if (documentType !== 'television-series') common.push({ id: 'synopsis', label: 'Synopsis', hint: 'The full story, including the ending' });
    }
    common.push({ id: 'setting', label: 'Setting & Context', hint: 'Culture, period, and lived world' });
    common.push({ id: 'review', label: 'Review & Approve', hint: 'Your official story bible' });
    return common;
  }, [documentType]);

  useEffect(() => {
    if (!Number.isInteger(projectId) || projectId < 1) {
      setError('Invalid project ID.');
      setLoading(false);
      return;
    }
    let active = true;
    Promise.all([
      api.getProject(projectId),
      api.getStory(projectId),
      api.listCharacters(projectId),
      api.listCharacterLinks(projectId),
      api.storyVersions(projectId),
    ]).then(([loadedProject, loadedStory, loadedCharacters, loadedLinks, loadedVersions]) => {
      if (!active) return;
      const loadedSections = normalizeDocumentSections(loadedStory.sections);
      setProject(loadedProject);
      setStory(loadedStory);
      setSections(loadedSections);
      setCharacters(loadedCharacters);
      setCharacterLinks(loadedLinks);
      if (loadedCharacters.length > 1) {
        setSourceCharacterId(String(loadedCharacters[0].id));
        setTargetCharacterId(String(loadedCharacters[1].id));
      }
      setVersions(loadedVersions);
      savedDocument.current = JSON.stringify(loadedSections);
    }).catch((reason: unknown) => {
      if (active) setError(reason instanceof Error ? reason.message : 'Project could not be loaded.');
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [projectId]);

  useEffect(() => {
    function handleAcceptedSuggestion(event: Event) {
      const request = event as CustomEvent<{ sections: StorySections; version: number }>;
      savedDocument.current = JSON.stringify(request.detail.sections);
      setSections(request.detail.sections);
      setStory((current) => current ? {
        ...current,
        sections: request.detail.sections,
        version: request.detail.version,
        updated_at: new Date().toISOString(),
      } : current);
      api.storyVersions(projectId).then(setVersions).catch((reason: unknown) => {
        setError(reason instanceof Error ? reason.message : 'Story history could not be refreshed.');
      });
    }
    window.addEventListener('scriptforge:story-update', handleAcceptedSuggestion);
    return () => window.removeEventListener('scriptforge:story-update', handleAcceptedSuggestion);
  }, [projectId]);

  useEffect(() => {
    if (!sections || !story || JSON.stringify(sections) === savedDocument.current) return;
    setSaveState('saving');
    const snapshot = structuredClone(sections);
    const timeout = window.setTimeout(() => {
      api.updateStory(projectId, snapshot)
        .then((saved) => {
          savedDocument.current = JSON.stringify(snapshot);
          setStory(saved);
          api.storyVersions(projectId).then(setVersions).catch((reason: unknown) => {
            setError(reason instanceof Error ? reason.message : 'Story history could not be refreshed.');
          });
          setSaveState('saved');
          setError('');
        })
        .catch((reason: unknown) => {
          setSaveState('error');
          setError(reason instanceof Error ? reason.message : 'Story changes could not be saved.');
        });
    }, 850);
    return () => window.clearTimeout(timeout);
  }, [projectId, sections, story]);

  const updateText = useCallback((path: string, value: string) => {
    setSections((current) => current ? updateAtPath(current, path, value) : current);
  }, []);

  async function refreshStoryVersion() {
    try {
      const currentStory = await api.getStory(projectId);
      setStory((current) => current ? { ...current, version: currentStory.version, updated_at: currentStory.updated_at } : current);
    } catch (reason) {
      setError(reason instanceof Error ? `Saved, but story version could not be refreshed: ${reason.message}` : 'Saved, but story version could not be refreshed.');
    }
  }

  function field(path: string, label: string, help?: string, rows = 4) {
    const value = sections ? getText(sections, path) : '';
    return (
      <label className="story-editor-field" key={path}>
        <span className="field-title">{label}</span>
        {help && <small>{help}</small>}
        <textarea rows={rows} value={value} onChange={(event) => updateText(path, event.target.value)} />
      </label>
    );
  }

  async function saveCharacterDraft() {
    if (characterSaveInProgress.current) {
      characterSavePending.current = true;
      return;
    }
    if (!activeCharacterDraft.current.name.trim()) return;
    characterSaveInProgress.current = true;
    setSavingCharacter(true);
    setError('');
    try {
      let saved: Character;
      do {
        characterSavePending.current = false;
        const draft = { ...activeCharacterDraft.current, name: activeCharacterDraft.current.name.trim() };
        const characterId = activeCharacterId.current;
        saved = characterId
          ? await api.updateCharacter(projectId, characterId, draft)
          : await api.createCharacter(projectId, draft);
        activeCharacterId.current = saved.id;
        if (JSON.stringify(activeCharacterDraft.current) !== JSON.stringify(draft)) {
          characterSavePending.current = true;
        }
      } while (characterSavePending.current);

      const isNew = !characters.some((item) => item.id === saved.id);
      setCharacters((current) => isNew
        ? [...current, saved]
        : current.map((item) => item.id === saved.id ? saved : item));
      if (isNew) {
        activeCharacterDraft.current = { ...saved };
        setEditingCharacter(saved.id);
        setEditingDraft({ ...saved });
        setCharacterDraft(emptyCharacter);
        setCharacterFormOpen(false);
      }
      setNotice(isNew ? 'Character added and saved.' : 'Character changes saved.');
      await refreshStoryVersion();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Character could not be saved.');
    } finally {
      setSavingCharacter(false);
      characterSaveInProgress.current = false;
      if (characterSavePending.current) {
        characterSavePending.current = false;
        void saveCharacterDraft();
      }
    }
  }

  function scheduleCharacterSave(draft: CharacterInput, characterId: number | null) {
    activeCharacterDraft.current = draft;
    activeCharacterId.current = characterId;
    if (characterSaveTimer.current !== null) window.clearTimeout(characterSaveTimer.current);
    if (!draft.name.trim()) return;
    characterSaveTimer.current = window.setTimeout(() => {
      characterSaveTimer.current = null;
      void saveCharacterDraft();
    }, 850);
  }

  function updateCharacterDraft(
    field: keyof CharacterInput,
    value: string,
    characterId: number | null,
  ) {
    const draft = { ...activeCharacterDraft.current, [field]: value };
    if (characterId === null) {
      setCharacterDraft(draft);
    } else {
      setEditingDraft(draft);
    }
    scheduleCharacterSave(draft, characterId);
  }

  function finishCharacterEdit() {
    if (characterSaveTimer.current !== null) {
      window.clearTimeout(characterSaveTimer.current);
      characterSaveTimer.current = null;
    }
    void saveCharacterDraft();
    setEditingCharacter(null);
  }

  function cancelNewCharacter() {
    if (characterSaveTimer.current !== null) {
      window.clearTimeout(characterSaveTimer.current);
      characterSaveTimer.current = null;
    }
    activeCharacterDraft.current = emptyCharacter;
    activeCharacterId.current = null;
    setCharacterDraft(emptyCharacter);
    setCharacterFormOpen(false);
  }

  async function removeCharacter(character: Character) {
    if (!window.confirm(`Remove ${character.name} from this project?`)) return;
    try {
      await api.deleteCharacter(projectId, character.id);
      setCharacters((current) => current.filter((item) => item.id !== character.id));
      setCharacterLinks((current) => current.filter((link) => (
        link.source_character_id !== character.id && link.target_character_id !== character.id
      )));
      setNotice(`${character.name} removed.`);
      await refreshStoryVersion();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Character could not be removed.');
    }
  }

  async function createCharacterLink(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSavingLink(true);
    setError('');
    try {
      const link = await api.createCharacterLink(projectId, {
        source_character_id: Number(sourceCharacterId),
        target_character_id: Number(targetCharacterId),
        relationship: relationshipLabel,
      });
      setCharacterLinks((current) => [...current, link]);
      setRelationshipLabel('');
      setNotice('Character relationship saved.');
      await refreshStoryVersion();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Character relationship could not be saved.');
    } finally {
      setSavingLink(false);
    }
  }

  async function removeCharacterLink(link: CharacterLink) {
    try {
      await api.deleteCharacterLink(projectId, link.id);
      setCharacterLinks((current) => current.filter((item) => item.id !== link.id));
      setNotice('Character relationship removed.');
      await refreshStoryVersion();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Character relationship could not be removed.');
    }
  }

  function askAssistant(message: string, targetField = '') {
    window.dispatchEvent(new CustomEvent('scriptforge:assistant-prompt', {
      detail: { message, targetField },
    }));
  }

  async function approveStory() {
    if (!story || !sections) return;
    setApproving(true);
    setError('');
    setNotice('');
    try {
      const approved = await api.approveStory(projectId);
      const updated: StoryDocument = {
        ...story,
        approved_versions: [approved, ...story.approved_versions],
      };
      setStory(updated);
      setNotice(`Story Bible v${approved.version} approved and saved. Your draft remains editable.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Story Bible could not be approved.');
    } finally {
      setApproving(false);
    }
  }

  if (loading) return <div className="page-shell"><p className="muted-copy">Loading your story workspace…</p></div>;
  if (!project || !sections || !story) {
    return <div className="page-shell"><p className="form-error" role="alert">{error || 'Project not found.'}</p><Link href="/dashboard">Back to dashboard</Link></div>;
  }

  const currentTab = tabs.find((item) => item.id === tab) || tabs[0];
  const approvedVersion = story.approved_versions[0];
  const progressChecks = [
    Boolean(getText(sections, 'logline').trim()),
    Boolean(getText(sections, 'premise').trim()),
    Boolean(getText(sections, 'theme_question').trim()),
    documentType === 'television-series'
      ? Boolean(getText(sections, 'series.synopsis').trim())
      : documentType === 'documentary'
        ? Boolean(getText(sections, 'documentary.subject').trim())
        : Boolean(getText(sections, 'synopsis').trim()),
    isRecord(sections.setting) && Object.entries(sections.setting).some(([key, value]) => key !== 'language' && typeof value === 'string' && value.trim()),
  ];
  const completedChecks = progressChecks.filter(Boolean).length + (story.approved_versions.length > 0 ? 1 : 0);
  const progress = Math.round(completedChecks / 6 * 100);
  const documentary = isRecord(sections.documentary) ? sections.documentary : {};

  return (
    <div className="story-workspace">
      <header className="story-project-heading">
        <div>
          <Link href="/dashboard" className="breadcrumb-link">← All projects</Link>
          <p className="eyebrow">Stage 01 · Story Development</p>
          <h1>{project.title}</h1>
          <p className="muted-copy">{project.genres.join(' · ') || project.genre} · {project.production_type.replaceAll('-', ' ')}</p>
        </div>
        <div className={`save-indicator ${saveState}`}>
          <span className="save-dot" />
          {saveState === 'saving' ? 'Saving changes…' : saveState === 'error' ? 'Save failed' : `Saved · v${story.version}`}
        </div>
      </header>

      <div className="stage-progress-banner">
        <div><span className="stage-progress-kicker">Story Development</span><strong>{progress}% developed</strong></div>
        <div className="progress-bar"><span style={{ width: `${progress}%` }} /></div>
        {approvedVersion && <span className="approved-indicator">Story Bible v{approvedVersion.version} approved</span>}
      </div>

      {error && <p className="form-error story-notice" role="alert">{error}</p>}
      {notice && <p className="form-success story-notice" role="status">{notice}</p>}

      <nav className="story-tabs" aria-label="Story development sections">
        {tabs.map((item, index) => (
          <button type="button" key={item.id} className={tab === item.id ? 'active' : ''} onClick={() => setTab(item.id)}>
            <span>{String(index + 1).padStart(2, '0')}</span>{item.label}
          </button>
        ))}
      </nav>

      <div className="story-content">
        <section className="story-content-heading">
          <p className="eyebrow">{currentTab.hint}</p>
          <h2>{currentTab.label}</h2>
        </section>

        {tab === 'logline' && (
          <div className="writing-surface">
            <p className="editorial-prompt">A logline is your story distilled to its essential dramatic promise.</p>
            {field('logline', 'Logline', 'Aim for one or two sentences: protagonist, goal, obstacle, stakes, and what makes this story distinct.', 5)}
            <button type="button" className="secondary-button" onClick={() => askAssistant(
              `Evaluate the current logline. Check whether it makes the protagonist, goal, obstacle, stakes, and distinctive hook clear. Explain what is missing or weak, then offer exactly three alternative loglines with the creative direction of each. Do not change the draft. Current logline: ${getText(sections, 'logline') || '(not written yet)'}`,
              'logline',
            )}>Ask AI to evaluate the logline</button>
          </div>
        )}

        {tab === 'premise' && (
          <div className="writing-surface">
            <p className="editorial-prompt">Separate the story&apos;s subject from the dramatic premise and the question beneath it.</p>
            {field('story_about', 'What is the story about?', 'Name the subject, situation, or central human experience.', 3)}
            {field('premise', 'Premise', 'Describe the dramatic situation and the central movement of the story.', 4)}
            {field('theme_question', 'Question the story explores', 'Frame the central idea as a question, not a lesson.', 3)}
            {field('deeper_meaning', 'Deeper meaning / theme', 'What might the story reveal about that question? Keep it open to interpretation.', 3)}
            {field('audience_response', 'What should the audience feel or think afterward?', undefined, 3)}
            <button type="button" className="secondary-button" onClick={() => askAssistant(
              `Review the premise and theme fields. Distinguish the subject, premise, and theme. Flag contradictions or missed opportunities and explain why; offer alternatives without rewriting approved content.`,
            )}>Ask AI to examine premise and theme</button>
          </div>
        )}

        {tab === 'characters' && (
          <div className="writing-surface">
            <p className="editorial-prompt">Build people with agency, contradictions, and relationships. Documentary projects use real interview subjects instead.</p>
            {characters.length === 0 && <p className="muted-copy">No characters yet. Add one when the story calls for it.</p>}
            <div className="character-workspace-list">
              {characters.map((character) => (
                <article className="character-workspace-card" key={character.id}>
                  {editingCharacter === character.id ? (
                    <CharacterEditor
                      value={editingDraft}
                      onChange={(key, value) => updateCharacterDraft(key, value, character.id)}
                      onCancel={finishCharacterEdit}
                      saving={savingCharacter}
                    />
                  ) : (
                    <>
                      <div className="character-card-title"><div><p className="eyebrow">Character</p><h3>{character.name}</h3></div><span className="tag">{character.occupation || character.role || 'Unassigned'}</span></div>
                      <div className="character-summary">
                        {character.goal && <p><strong>Wants:</strong> {character.goal}</p>}
                        {character.internal_need && <p><strong>Needs:</strong> {character.internal_need}</p>}
                        {character.fear && <p><strong>Fears:</strong> {character.fear}</p>}
                        {character.character_function && <p><strong>Function:</strong> {character.character_function}</p>}
                      </div>
                      <div className="actions-row">
                        <button type="button" className="text-button" onClick={() => {
                          activeCharacterDraft.current = { ...emptyCharacter, ...character };
                          activeCharacterId.current = character.id;
                          setEditingCharacter(character.id);
                          setEditingDraft({ ...emptyCharacter, ...character });
                        }}>Edit</button>
                        <button type="button" className="text-button danger-button" onClick={() => removeCharacter(character)}>Remove character</button>
                      </div>
                    </>
                  )}
                </article>
              ))}
            </div>
            {characters.length > 1 && (
              <section className="character-links-panel">
                <div><p className="eyebrow">Character web</p><h3>Relationships</h3></div>
                <form className="character-link-form" onSubmit={createCharacterLink}>
                  <label>Character
                    <select value={sourceCharacterId} onChange={(event) => setSourceCharacterId(event.target.value)}>
                      {characters.map((person) => <option key={person.id} value={person.id}>{person.name}</option>)}
                    </select>
                  </label>
                  <label>Relationship
                    <input required maxLength={240} value={relationshipLabel} onChange={(event) => setRelationshipLabel(event.target.value)} placeholder="e.g. mentor to" />
                  </label>
                  <label>Linked to
                    <select value={targetCharacterId} onChange={(event) => setTargetCharacterId(event.target.value)}>
                      {characters.filter((person) => String(person.id) !== sourceCharacterId).map((person) => <option key={person.id} value={person.id}>{person.name}</option>)}
                    </select>
                  </label>
                  <button type="submit" className="secondary-button" disabled={savingLink || !sourceCharacterId || !targetCharacterId || sourceCharacterId === targetCharacterId}>{savingLink ? 'Saving…' : '＋ Link characters'}</button>
                </form>
                {characterLinks.length > 0 ? (
                  <ul className="character-links-list">
                    {characterLinks.map((link) => {
                      const source = characters.find((person) => person.id === link.source_character_id);
                      const target = characters.find((person) => person.id === link.target_character_id);
                      return <li key={link.id}><span><strong>{source?.name || 'Character'}</strong> {link.relationship} <strong>{target?.name || 'Character'}</strong></span><button type="button" className="text-button danger-button" onClick={() => removeCharacterLink(link)}>Remove</button></li>;
                    })}
                  </ul>
                ) : <p className="muted-copy">Link characters to map their story relationships.</p>}
              </section>
            )}
            {characterFormOpen ? (
              <CharacterEditor
                value={characterDraft}
                onChange={(key, value) => updateCharacterDraft(key, value, null)}
                onCancel={cancelNewCharacter}
                saving={savingCharacter}
                isNew
              />
            ) : (
              <button type="button" className="secondary-button" onClick={() => {
                activeCharacterDraft.current = emptyCharacter;
                activeCharacterId.current = null;
                setCharacterDraft(emptyCharacter);
                setCharacterFormOpen(true);
              }}>＋ Add a character</button>
            )}
            <button type="button" className="text-button" onClick={() => askAssistant(
              `Evaluate the current characters for weak motivation, redundancy, lack of story function, and inconsistencies. Explain concerns and offer alternatives; do not invent new characters without the writer's approval.`,
            )}>Ask AI to review character function and motivation</button>
          </div>
        )}

        {tab === 'synopsis' && (
          <div className="writing-surface">
            <p className="editorial-prompt">Write the full story, including the ending. This is a private development space, not a screenplay draft.</p>
            {field('synopsis', 'Full synopsis', 'Clarity, progression, conflict, stakes, character change, and the ending all matter.', 16)}
            <button type="button" className="secondary-button" onClick={() => askAssistant(
              `Evaluate the synopsis for clarity, progression, conflict, stakes, character development, and ending strength. If weak, explain why and offer three distinct improvement directions. Do not rewrite it or change the ending without approval.`,
              'synopsis',
            )}>Ask AI to evaluate the synopsis</button>
          </div>
        )}

        {tab === 'series' && (
          <div className="writing-surface">
            <p className="editorial-prompt">Develop the series engine, the season arc, and the story that can sustain episodes.</p>
            {field('series.title', 'Series title')}
            {field('series.logline', 'Series logline', 'Protagonist, ongoing goal, central obstacle, stakes, and series hook.', 4)}
            {field('series.premise', 'Series premise', undefined, 4)}
            {field('series.theme', 'Theme', undefined, 3)}
            {field('series.synopsis', 'Series synopsis', 'Describe the series arc; keep episode outcomes open to development.', 8)}
            {field('series.main_characters', 'Main characters', 'Use established character profiles or note who still needs development.', 4)}
            {field('series.central_conflict', 'Central conflict', undefined, 4)}
            <div className="form-grid">
              <label className="story-editor-field">Number of seasons<input type="number" min={1} max={100} value={text(getValue(sections, 'series.number_of_seasons'))} onChange={(event) => setSections((current) => current ? ({
                ...current,
                series: { ...(isRecord(current.series) ? current.series : {}), number_of_seasons: event.target.value ? Number(event.target.value) : '' },
              }) : current)} /></label>
              <label className="story-editor-field">Episodes per season<input type="number" min={1} max={100} value={text(getValue(sections, 'series.episodes_per_season'))} onChange={(event) => setSections((current) => current ? ({
                ...current,
                series: { ...(isRecord(current.series) ? current.series : {}), episodes_per_season: event.target.value ? Number(event.target.value) : '' },
              }) : current)} /></label>
              <label className="story-editor-field">Episode duration<input value={getText(sections, 'series.episode_duration')} onChange={(event) => updateText('series.episode_duration', event.target.value)} placeholder="15, 30, 45, or 60 minutes" /></label>
            </div>
            <button type="button" className="secondary-button" onClick={() => askAssistant(
              'Examine the series engine, central conflict, season plan, and episode duration. Identify what could sustain the series and what needs clarification. Keep all suggestions distinct from the writer’s draft.',
            )}>Ask AI to examine the series engine</button>
          </div>
        )}

        {tab === 'documentary' && (
          <div className="writing-surface documentary-surface">
            <p className="documentary-notice"><strong>Documentary development</strong> · No fictional characters or invented endings are required. Track the status of each claim or source below.</p>
            {([
              ['subject', 'Subject'],
              ['central_question', 'Central question'],
              ['thesis', 'Thesis / perspective'],
              ['research_direction', 'Research direction'],
            ] as const).map(([key, label]) => {
              const value = documentary[key];
              const item = isRecord(value) ? value : { text: '', status: 'Needs Verification' };
              return (
                <div className="documentary-item" key={key}>
                  <label className="story-editor-field"><span className="field-title">{label}</span>
                    <textarea rows={3} value={typeof item.text === 'string' ? item.text : ''} onChange={(event) => {
                      const next = { ...documentary, [key]: { ...item, text: event.target.value } };
                      setSections((current) => current ? { ...current, documentary: next } : current);
                    }} />
                  </label>
                  <label className="status-select">Status
                    <select value={docStatuses.includes(item.status as DocStatus) ? item.status as DocStatus : 'Needs Verification'} onChange={(event) => {
                      const next = { ...documentary, [key]: { ...item, status: event.target.value as DocStatus } };
                      setSections((current) => current ? { ...current, documentary: next } : current);
                    }}>{docStatuses.map((status) => <option key={status}>{status}</option>)}</select>
                  </label>
                </div>
              );
            })}
            {([
              ['interview_subjects', 'Interview subjects'],
              ['evidence_sources', 'Evidence and sources'],
              ['archival_materials', 'Archival materials'],
            ] as const).map(([key, title]) => {
              const items = getDocumentItems(sections, `documentary.${key}`);
              return (
                <section className="documentary-list-section" key={key}>
                  <div className="documentary-section-heading"><h3>{title}</h3><button type="button" className="text-button" onClick={() => setSections((current) => current ? setDocumentItems(current, `documentary.${key}`, [...getDocumentItems(current, `documentary.${key}`), { text: '', status: 'Needs Verification' }]) : current)}>＋ Add item</button></div>
                  {items.map((item, index) => (
                    <div className="documentary-item" key={`${key}-${index}`}>
                      <label className="story-editor-field"><span className="field-title">{title.slice(0, -1)} {index + 1}</span><textarea rows={2} value={item.text} onChange={(event) => setSections((current) => current ? setDocumentItems(current, `documentary.${key}`, getDocumentItems(current, `documentary.${key}`).map((entry, itemIndex) => itemIndex === index ? { ...entry, text: event.target.value } : entry)) : current)} /></label>
                      <label className="status-select">Status<select value={item.status} onChange={(event) => setSections((current) => current ? setDocumentItems(current, `documentary.${key}`, getDocumentItems(current, `documentary.${key}`).map((entry, itemIndex) => itemIndex === index ? { ...entry, status: event.target.value as DocStatus } : entry)) : current)}>{docStatuses.map((status) => <option key={status}>{status}</option>)}</select></label>
                      <button type="button" className="text-button danger-button" onClick={() => setSections((current) => current ? setDocumentItems(current, `documentary.${key}`, getDocumentItems(current, `documentary.${key}`).filter((_, itemIndex) => itemIndex !== index)) : current)}>Remove</button>
                    </div>
                  ))}
                </section>
              );
            })}
            <button type="button" className="secondary-button" onClick={() => askAssistant(
              'Review this documentary development without inventing fictional characters or outcomes. Identify gaps in the research direction, evidence, interview plan, and claims that need verification. Clearly separate documented facts from creative assumptions.',
            )}>Ask AI to review research direction</button>
          </div>
        )}

        {tab === 'setting' && (
          <div className="writing-surface">
            <p className="context-warning"><strong>Context matters.</strong> The AI assistant must respect the details in this section. Keep known facts separate from assumptions; record research questions when uncertain.</p>
            <div className="setting-grid">
              {settingFields.map(([key, label, hint]) => (
                <label className="story-editor-field" key={key}><span className="field-title">{label}</span><small>{hint}</small><textarea rows={2} value={getText(sections, `setting.${key}`)} onChange={(event) => updateText(`setting.${key}`, event.target.value)} /></label>
              ))}
            </div>
            <button type="button" className="secondary-button" onClick={() => askAssistant(
              'Review the current setting, culture, and historical context. Identify anachronisms or contradictions and list research questions. Do not invent historical facts; clearly label documented facts versus creative assumptions.',
            )}>Ask AI to check context and research questions</button>
          </div>
        )}

        {tab === 'review' && (
          <div className="review-layout">
            <div className="writing-surface">
              <p className="editorial-prompt">Review the complete development document. Only you can approve this Story Bible.</p>
              <article className="review-document">
                <div className="review-title"><p className="eyebrow">ScriptForge · Story Bible</p><h3>{project.title}</h3><p>{project.production_type.replaceAll('-', ' ')} · {project.genres.join(', ') || project.genre} · {project.expected_duration || 'Duration not set'}</p></div>
                {([
                  ['Logline', getText(sections, 'logline')],
                  ['What the story is about', getText(sections, 'story_about')],
                  ['Premise', getText(sections, 'premise')],
                  ['Theme question', getText(sections, 'theme_question')],
                  ['Deeper meaning', getText(sections, 'deeper_meaning')],
                  ['Audience response', getText(sections, 'audience_response')],
                  ['Synopsis', getText(sections, 'synopsis')],
                ] as Array<[string, string]>).filter(([, value]) => value.trim()).map(([label, value]) => <section key={label}><h4>{label}</h4><p>{value}</p></section>)}
                {project.production_type === 'television-series' && (
                  <section><h4>Series Development</h4>{Object.entries(isRecord(sections.series) ? sections.series : {}).filter(([, value]) => typeof value === 'string' && value.trim()).map(([key, value]) => <p key={key}><strong>{key.replaceAll('_', ' ')}:</strong> {String(value)}</p>)}</section>
                )}
                {project.production_type === 'documentary' && (
                  <section><h4>Documentary Development</h4>{Object.entries(documentary).map(([key, value]) => {
                    if (Array.isArray(value)) return <p key={key}><strong>{key.replaceAll('_', ' ')}:</strong> {value.map((item) => isRecord(item) ? `${String(item.text || '')} (${String(item.status || '')})` : '').filter(Boolean).join(' · ')}</p>;
                    return isRecord(value) ? <p key={key}><strong>{key.replaceAll('_', ' ')}:</strong> {String(value.text || '')} <em>({String(value.status || '')})</em></p> : null;
                  })}</section>
                )}
                {project.production_type !== 'documentary' && characters.length > 0 && <section><h4>Characters</h4>{characters.map((person) => <p key={person.id}><strong>{person.name}</strong>{person.goal ? ` · Wants: ${person.goal}` : ''}{person.internal_need ? ` · Needs: ${person.internal_need}` : ''}</p>)}</section>}
                <section><h4>Setting and historical context</h4>{settingFields.map(([key, label]) => {
                  const value = getText(sections, `setting.${key}`);
                  return value ? <p key={key}><strong>{label}:</strong> {value}</p> : null;
                })}</section>
              </article>
              <div className="form-field unresolved-questions"><label htmlFor="unresolved">Unresolved story questions</label><small>What still needs a decision, research, or a conversation?</small>
                <textarea id="unresolved" rows={4} value={Array.isArray(sections.unresolved_questions) ? sections.unresolved_questions.map(text).join('\n') : ''} onChange={(event) => setSections((current) => current ? { ...current, unresolved_questions: event.target.value.split('\n') } : current)} placeholder="One question per line" />
              </div>
              <div className="form-field"><label htmlFor="assessment">AI development assessment</label><small>Request an assessment in the AI panel; review it before adding it here.</small>
                <textarea id="assessment" rows={5} value={getText(sections, 'assessment')} onChange={(event) => updateText('assessment', event.target.value)} placeholder="Your assessment or an AI suggestion you chose to include" />
              </div>
              <button type="button" className="text-button" onClick={() => askAssistant(
                'Assess this complete story development document: what is coherent, what feels unresolved, and what questions should the writer consider before approval? Give specific reasons, identify assumptions and contradictions, and do not make decisions or rewrite the story.',
                'assessment',
              )}>Ask AI for a development assessment</button>
              {approvedVersion && <p className="approved-indicator">Latest approved version: Story Bible v{approvedVersion.version} · {new Date(approvedVersion.created_at).toLocaleString()}</p>}
              <div className="approval-gate">
                <div><p className="eyebrow">Writer approval</p><h3>Make this the official Story Bible?</h3><p>Approval saves an immutable, versioned snapshot. Your working draft remains editable, and approving later edits creates another version.</p></div>
                <button type="button" className="primary-button" disabled={approving || saveState === 'saving' || saveState === 'error'} onClick={approveStory}>{approving ? 'Approving…' : `Approve Story Bible${approvedVersion ? ' · Create new version' : ''}`}</button>
              </div>
              <div className="version-history">
                <button type="button" className="text-button" onClick={() => setShowVersions((current) => !current)}>{showVersions ? 'Hide' : 'View'} story document history ({versions.length})</button>
                {showVersions && <div className="version-list">{versions.map((item) => <details key={item.version}><summary>Draft version {item.version} · {new Date(item.created_at).toLocaleString()}</summary><pre>{JSON.stringify({ sections: item.sections, characters: item.characters, character_links: item.character_links }, null, 2)}</pre></details>)}</div>}
                {story.approved_versions.map((item) => <details className="approved-version" key={item.id}><summary>Approved Story Bible v{item.version} · {new Date(item.created_at).toLocaleString()}</summary><pre>{JSON.stringify(item.snapshot, null, 2)}</pre></details>)}
              </div>
            </div>
          </div>
        )}
      </div>
      {tab !== 'review' && <footer className="story-footer"><span>Autosaves as you write · Your decisions are always yours</span><button type="button" className="text-button" onClick={() => setTab('review')}>Continue to review →</button></footer>}
    </div>
  );
}
