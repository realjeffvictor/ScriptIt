'use client';

import { FormEvent, useEffect, useState } from 'react';
import Link from 'next/link';

import { api, Character, CharacterInput, Project, StoryContext, StoryField } from '@/lib/api';
import {
  CharacterProfileAssistant,
  StoryFieldAssistant,
} from '@/components/ai-assistant/story-bible-assistants';

const emptyCharacter: CharacterInput = {
  name: '',
  age: '',
  role: '',
  background: '',
  goal: '',
  internal_need: '',
  fear: '',
  weakness: '',
  arc: '',
};

function CharacterFields({
  value,
  onChange,
  prefix,
  context,
  onApplySuggestion,
}: {
  value: CharacterInput;
  onChange: (field: keyof CharacterInput, nextValue: string) => void;
  prefix: string;
  context: StoryContext;
  onApplySuggestion: (character: CharacterInput) => void;
}) {
  return (
    <>
      <div className="two-col">
        <label>
          {prefix} name
          <input required value={value.name} onChange={(event) => onChange('name', event.target.value)} />
        </label>
        <label>
          Age
          <input value={value.age ?? ''} onChange={(event) => onChange('age', event.target.value)} />
        </label>
        <label>
          Role
          <input value={value.role ?? ''} onChange={(event) => onChange('role', event.target.value)} />
        </label>
        <label>
          External goal
          <input value={value.goal ?? ''} onChange={(event) => onChange('goal', event.target.value)} />
        </label>
        <label>
          Internal need
          <input value={value.internal_need ?? ''} onChange={(event) => onChange('internal_need', event.target.value)} />
        </label>
        <label>
          Greatest fear
          <input value={value.fear ?? ''} onChange={(event) => onChange('fear', event.target.value)} />
        </label>
        <label>
          Weakness
          <input value={value.weakness ?? ''} onChange={(event) => onChange('weakness', event.target.value)} />
        </label>
      </div>
      <label>
        Background
        <textarea value={value.background ?? ''} onChange={(event) => onChange('background', event.target.value)} />
      </label>
      <label>
        Character arc
        <textarea value={value.arc ?? ''} onChange={(event) => onChange('arc', event.target.value)} />
      </label>
      <CharacterProfileAssistant
        currentCharacter={value}
        context={context}
        onApply={onApplySuggestion}
      />
    </>
  );
}

function toCharacterInput(character: Character): CharacterInput {
  return {
    name: character.name,
    age: character.age,
    role: character.role,
    background: character.background,
    goal: character.goal,
    internal_need: character.internal_need,
    fear: character.fear,
    weakness: character.weakness,
    arc: character.arc,
  };
}

export default function StoryPage({ params }: { params: { projectId: string } }) {
  const projectId = Number(params.projectId);
  const [project, setProject] = useState<Project | null>(null);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [storyDraft, setStoryDraft] = useState({
    logline: '',
    premise: '',
    theme: '',
    synopsis: '',
  });
  const [newCharacter, setNewCharacter] = useState<CharacterInput>(emptyCharacter);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editingCharacter, setEditingCharacter] = useState<CharacterInput>(emptyCharacter);
  const [isLoading, setIsLoading] = useState(true);
  const [isSavingStory, setIsSavingStory] = useState(false);
  const [isSavingCharacter, setIsSavingCharacter] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    if (!Number.isInteger(projectId) || projectId < 1) {
      setError('Invalid project ID.');
      setIsLoading(false);
      return () => { active = false; };
    }

    Promise.all([api.getProject(projectId), api.listCharacters(projectId)])
      .then(([loadedProject, loadedCharacters]) => {
        if (!active) return;
        setProject(loadedProject);
        setCharacters(loadedCharacters);
        setStoryDraft({
          logline: loadedProject.logline ?? '',
          premise: loadedProject.premise ?? '',
          theme: loadedProject.theme ?? '',
          synopsis: loadedProject.synopsis ?? '',
        });
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(requestError instanceof Error ? requestError.message : 'Project could not be loaded.');
        }
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });

    return () => { active = false; };
  }, [projectId]);

  function updateCharacterDraft(
    setter: (updater: (current: CharacterInput) => CharacterInput) => void,
    field: keyof CharacterInput,
    value: string,
  ) {
    setter((current) => ({ ...current, [field]: value }));
  }

  async function saveStory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!project) return;
    setError('');
    setNotice('');
    setIsSavingStory(true);
    try {
      const savedProject = await api.updateProject(project.id, storyDraft);
      setProject(savedProject);
      setNotice('Story foundation saved.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Story foundation could not be saved.');
    } finally {
      setIsSavingStory(false);
    }
  }

  async function createCharacter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    setNotice('');
    setIsSavingCharacter(true);
    try {
      const savedCharacter = await api.createCharacter(projectId, newCharacter);
      setCharacters((current) => [...current, savedCharacter]);
      setNewCharacter(emptyCharacter);
      setNotice('Character saved.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Character could not be saved.');
    } finally {
      setIsSavingCharacter(false);
    }
  }

  async function saveCharacter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (editingId === null) return;
    setError('');
    setNotice('');
    try {
      const savedCharacter = await api.updateCharacter(projectId, editingId, editingCharacter);
      setCharacters((current) => current.map((item) => item.id === savedCharacter.id ? savedCharacter : item));
      setEditingId(null);
      setNotice('Character changes saved.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Character could not be updated.');
    }
  }

  async function removeCharacter(characterId: number) {
    if (!window.confirm('Delete this character? This cannot be undone.')) return;
    setError('');
    setNotice('');
    try {
      await api.deleteCharacter(projectId, characterId);
      setCharacters((current) => current.filter((character) => character.id !== characterId));
      setNotice('Character deleted.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Character could not be deleted.');
    }
  }

  if (isLoading) {
    return <main className="page-shell"><p className="muted-copy">Loading project…</p></main>;
  }
  if (!project) {
    return (
      <main className="page-shell">
        <p className="form-error" role="alert">{error || 'Project not found.'}</p>
        <Link href="/projects">Back to projects</Link>
      </main>
    );
  }

  const storyContext: StoryContext = {
    title: project.title,
    production_type: project.production_type,
    genre: project.genre,
    subgenre: project.subgenre,
    setting: project.setting,
    historical_period: project.historical_period,
    target_audience: project.target_audience,
    ...storyDraft,
    existing_characters: characters.map(toCharacterInput),
  };

  return (
    <main className="page-shell">
      <header className="section-header">
        <div>
          <p className="eyebrow">Project workspace</p>
          <h1>{project.title}</h1>
          <p className="muted-copy">
            {project.production_type.replaceAll('-', ' ')} · {project.genre}
            {project.setting ? ` · ${project.setting}` : ''}
            {project.historical_period ? ` · ${project.historical_period}` : ''}
          </p>
        </div>
        <nav className="workspace-nav" aria-label="Project workflow">
          <Link href={`/projects/${project.id}/story`} className="active">Story</Link>
          <Link href={`/projects/${project.id}/screenplay`}>Screenplay</Link>
          <Link href={`/projects/${project.id}/production`}>Production</Link>
        </nav>
      </header>

      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="form-success" role="status">{notice}</p>}

      <section className="panel-grid two-up">
        <div className="panel">
          <h2>Story development</h2>
          <p className="muted-copy ai-privacy-note">
            When you ask for options, your current story details and character profiles are sent to the
            configured AI provider. Suggestions only enter your draft when you choose them.
          </p>
          <form className="project-form" onSubmit={saveStory}>
            {([
              ['logline', 'Logline'],
              ['premise', 'Premise'],
              ['theme', 'Theme'],
              ['synopsis', 'Synopsis'],
            ] as const).map(([field, label]) => (
              <div className="story-ai-field" key={field}>
                <label htmlFor={`story-${field}`}>
                  {label}
                  <textarea
                    id={`story-${field}`}
                    value={storyDraft[field]}
                    onChange={(event) => setStoryDraft((current) => ({ ...current, [field]: event.target.value }))}
                  />
                </label>
                <StoryFieldAssistant
                  field={field}
                  currentValue={storyDraft[field]}
                  context={storyContext}
                  onApply={(value) => setStoryDraft((current) => ({ ...current, [field]: value }))}
                />
              </div>
            ))}
            <button type="submit" className="primary-button" disabled={isSavingStory}>
              {isSavingStory ? 'Saving…' : 'Save story foundation'}
            </button>
          </form>
        </div>

        <div className="panel">
          <h2>Characters</h2>
          {project.production_type === 'documentary' ? (
            <p className="muted-copy">
              Documentary projects are not required to use fictional characters. Add real participants
              here only when useful to your research and narrative.
            </p>
          ) : (
            <form className="project-form character-form" onSubmit={createCharacter}>
              <h3>Add a character</h3>
              <CharacterFields
                value={newCharacter}
                prefix="Character"
                context={storyContext}
                onChange={(field, value) => updateCharacterDraft(setNewCharacter, field, value)}
                onApplySuggestion={setNewCharacter}
              />
              <button type="submit" className="primary-button" disabled={isSavingCharacter}>
                {isSavingCharacter ? 'Saving…' : 'Add character'}
              </button>
            </form>
          )}

          <div className="stack-list character-list">
            {characters.length === 0 ? (
              <p className="muted-copy">No characters added yet.</p>
            ) : characters.map((character) => (
              <article key={character.id} className="character-card">
                {editingId === character.id ? (
                  <form className="project-form" onSubmit={saveCharacter}>
                    <CharacterFields
                      value={editingCharacter}
                      prefix="Character"
                      context={storyContext}
                      onChange={(field, value) => updateCharacterDraft(setEditingCharacter, field, value)}
                      onApplySuggestion={setEditingCharacter}
                    />
                    <div className="actions-row">
                      <button type="submit" className="secondary-button">Save changes</button>
                      <button type="button" className="text-button" onClick={() => setEditingId(null)}>Cancel</button>
                    </div>
                  </form>
                ) : (
                  <>
                    <div className="project-topline">
                      <h3>{character.name}</h3>
                      {character.role && <span className="tag">{character.role}</span>}
                    </div>
                    {character.age && <p>Age: {character.age}</p>}
                    {character.goal && <p><strong>Goal:</strong> {character.goal}</p>}
                    {character.internal_need && <p><strong>Need:</strong> {character.internal_need}</p>}
                    {character.arc && <p><strong>Arc:</strong> {character.arc}</p>}
                    <div className="actions-row">
                      <button
                        type="button"
                        className="text-button"
                        onClick={() => {
                          setEditingId(character.id);
                          setEditingCharacter(toCharacterInput(character));
                        }}
                      >
                        Edit
                      </button>
                      <button type="button" className="text-button danger-button" onClick={() => removeCharacter(character.id)}>
                        Delete
                      </button>
                    </div>
                  </>
                )}
              </article>
            ))}
          </div>
        </div>
      </section>
    </main>
  );
}
