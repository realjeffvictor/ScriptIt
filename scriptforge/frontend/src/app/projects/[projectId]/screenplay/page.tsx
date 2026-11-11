'use client';

import { FormEvent, useEffect, useState } from 'react';
import Link from 'next/link';

import { api, Project, Scene, SceneInput } from '@/lib/api';

type ScreenplayDraft = {
  screenplay_outline: string;
  screenplay_notes: string;
};

const emptyScene: SceneInput = {
  heading: '',
  location: '',
  time_of_day: '',
  beat: '',
  action: '',
  characters: '',
};

function toSceneInput(scene: Scene): SceneInput {
  return {
    heading: scene.heading,
    location: scene.location ?? '',
    time_of_day: scene.time_of_day ?? '',
    beat: scene.beat,
    action: scene.action ?? '',
    characters: scene.characters ?? '',
  };
}

export default function ScreenplayPage({ params }: { params: { projectId: string } }) {
  const projectId = Number(params.projectId);
  const [project, setProject] = useState<Project | null>(null);
  const [scenes, setScenes] = useState<Scene[]>([]);
  const [sceneDrafts, setSceneDrafts] = useState<Record<number, SceneInput>>({});
  const [newScene, setNewScene] = useState<SceneInput>(emptyScene);
  const [screenplayDraft, setScreenplayDraft] = useState<ScreenplayDraft>({
    screenplay_outline: '',
    screenplay_notes: '',
  });
  const [isSaving, setIsSaving] = useState(false);
  const [isAddingScene, setIsAddingScene] = useState(false);
  const [isReorderingScenes, setIsReorderingScenes] = useState(false);
  const [savingSceneIds, setSavingSceneIds] = useState<Set<number>>(new Set());
  const [deletingSceneIds, setDeletingSceneIds] = useState<Set<number>>(new Set());
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    Promise.all([api.getProject(projectId), api.listScenes(projectId)])
      .then(([loadedProject, loadedScenes]) => {
        setProject(loadedProject);
        setScenes(loadedScenes);
        setSceneDrafts(Object.fromEntries(loadedScenes.map((scene) => [scene.id, toSceneInput(scene)])));
        setScreenplayDraft({
          screenplay_outline: loadedProject.screenplay_outline ?? '',
          screenplay_notes: loadedProject.screenplay_notes ?? '',
        });
      })
      .catch((requestError: unknown) => {
        setError(requestError instanceof Error ? requestError.message : 'Project could not be loaded.');
      });
  }, [projectId]);

  async function addScene(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    setNotice('');
    setIsAddingScene(true);
    try {
      const savedScene = await api.createScene(projectId, newScene);
      setScenes((current) => [...current, savedScene]);
      setSceneDrafts((current) => ({ ...current, [savedScene.id]: toSceneInput(savedScene) }));
      setNewScene(emptyScene);
      setNotice('Scene added.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Scene could not be added.');
    } finally {
      setIsAddingScene(false);
    }
  }

  function updateSceneDraft(sceneId: number, field: keyof SceneInput, value: string) {
    setSceneDrafts((current) => ({
      ...current,
      [sceneId]: { ...current[sceneId], [field]: value },
    }));
  }

  async function saveScene(sceneId: number) {
    const draft = sceneDrafts[sceneId];
    if (!draft) return;
    setError('');
    setNotice('');
    setSavingSceneIds((current) => new Set(current).add(sceneId));
    try {
      const savedScene = await api.updateScene(projectId, sceneId, draft);
      setScenes((current) => current.map((scene) => scene.id === sceneId ? savedScene : scene));
      setSceneDrafts((current) => ({ ...current, [sceneId]: toSceneInput(savedScene) }));
      setNotice('Scene saved.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Scene could not be saved.');
    } finally {
      setSavingSceneIds((current) => {
        const next = new Set(current);
        next.delete(sceneId);
        return next;
      });
    }
  }

  async function moveScene(sceneIndex: number, offset: -1 | 1) {
    const targetIndex = sceneIndex + offset;
    if (targetIndex < 0 || targetIndex >= scenes.length || isReorderingScenes) return;
    const reordered = [...scenes];
    [reordered[sceneIndex], reordered[targetIndex]] = [reordered[targetIndex], reordered[sceneIndex]];
    setError('');
    setNotice('');
    setIsReorderingScenes(true);
    try {
      setScenes(await api.reorderScenes(projectId, reordered.map((scene) => scene.id)));
      setNotice('Scene order saved.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Scene order could not be saved.');
    } finally {
      setIsReorderingScenes(false);
    }
  }

  async function removeScene(sceneId: number) {
    if (!window.confirm('Delete this scene? This cannot be undone.')) return;
    setError('');
    setNotice('');
    setDeletingSceneIds((current) => new Set(current).add(sceneId));
    try {
      await api.deleteScene(projectId, sceneId);
      setScenes((current) => current.filter((scene) => scene.id !== sceneId));
      setSceneDrafts((current) => {
        const next = { ...current };
        delete next[sceneId];
        return next;
      });
      setNotice('Scene deleted.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Scene could not be deleted.');
    } finally {
      setDeletingSceneIds((current) => {
        const next = new Set(current);
        next.delete(sceneId);
        return next;
      });
    }
  }

  async function saveScreenplay(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!project) return;
    setError('');
    setNotice('');
    setIsSaving(true);

    try {
      const savedProject = await api.updateProject(project.id, screenplayDraft);
      setProject(savedProject);
      setNotice('Screenplay notes saved.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Screenplay notes could not be saved.');
    } finally {
      setIsSaving(false);
    }
  }

  if (!project) {
    return (
      <main className="page-shell">
        {error
          ? <p className="form-error" role="alert">{error}</p>
          : <p className="muted-copy">Loading project…</p>}
      </main>
    );
  }

  return (
    <main className="page-shell">
      <header className="section-header">
        <div>
          <p className="eyebrow">{project.title}</p>
          <h1>Screenplay workspace</h1>
        </div>
        <nav className="workspace-nav" aria-label="Project workflow">
          <Link href={`/projects/${project.id}/story`}>Story</Link>
          <Link href={`/projects/${project.id}/screenplay`} className="active">Screenplay</Link>
          <Link href={`/projects/${project.id}/production`}>Production</Link>
        </nav>
      </header>

      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="form-success" role="status">{notice}</p>}

      <section className="panel-grid two-up">
        <div className="panel">
          <h2>Screenplay draft</h2>
          <form className="project-form" onSubmit={saveScreenplay}>
            <label>
              Scene outline
              <textarea
                value={screenplayDraft.screenplay_outline}
                onChange={(event) => setScreenplayDraft((current) => ({
                  ...current,
                  screenplay_outline: event.target.value,
                }))}
              />
            </label>
            <label>
              Script notes
              <textarea
                value={screenplayDraft.screenplay_notes}
                onChange={(event) => setScreenplayDraft((current) => ({
                  ...current,
                  screenplay_notes: event.target.value,
                }))}
              />
            </label>
            <button type="submit" className="primary-button" disabled={isSaving}>
              {isSaving ? 'Saving…' : 'Save screenplay'}
            </button>
          </form>
        </div>

        <div className="panel">
          <h2>Story foundation</h2>
          <p><strong>Logline:</strong> {project.logline || 'Not written yet.'}</p>
          <p><strong>Premise:</strong> {project.premise || 'Not written yet.'}</p>
          <p><strong>Theme:</strong> {project.theme || 'Not written yet.'}</p>
          <p className="muted-copy">Use this workspace to capture the outline, scene beats, and script notes that shape the final draft.</p>
          <Link href={`/projects/${project.id}/story`}>Edit story foundation</Link>
        </div>
      </section>

      <section className="panel scene-workspace" aria-labelledby="scenes-title">
        <div className="scene-workspace-heading">
          <div>
            <p className="eyebrow">From beats to pages</p>
            <h2 id="scenes-title">Scene-by-scene outline</h2>
            <p className="muted-copy">Build the story one scene at a time. Reorder scenes to reshape the sequence.</p>
          </div>
          <span className="tag">{scenes.length} {scenes.length === 1 ? 'scene' : 'scenes'}</span>
        </div>

        <form className="scene-create-form" onSubmit={addScene}>
          <div className="two-col">
            <label>
              Scene heading
              <input
                required
                maxLength={160}
                placeholder="INT. APARTMENT - NIGHT"
                value={newScene.heading}
                onChange={(event) => setNewScene((current) => ({ ...current, heading: event.target.value }))}
              />
            </label>
            <label>
              Story beat
              <input
                required
                maxLength={500}
                placeholder="What changes in this scene?"
                value={newScene.beat}
                onChange={(event) => setNewScene((current) => ({ ...current, beat: event.target.value }))}
              />
            </label>
          </div>
          <button type="submit" className="secondary-button" disabled={isAddingScene}>
            {isAddingScene ? 'Adding…' : 'Add scene'}
          </button>
        </form>

        {scenes.length === 0 ? (
          <p className="muted-copy scene-empty">No scenes yet. Add a scene with its heading and story beat to start your outline.</p>
        ) : (
          <ol className="scene-list">
            {scenes.map((scene, index) => {
              const draft = sceneDrafts[scene.id] ?? toSceneInput(scene);
              const isBusy = savingSceneIds.has(scene.id) || deletingSceneIds.has(scene.id);
              return (
                <li className="scene-card" key={scene.id}>
                  <div className="scene-card-heading">
                    <span className="scene-number">Scene {index + 1}</span>
                    <div className="scene-order-actions" aria-label={`Reorder scene ${index + 1}`}>
                      <button
                        type="button"
                        className="text-button"
                        aria-label={`Move scene ${index + 1} up`}
                        disabled={index === 0 || isReorderingScenes || isBusy}
                        onClick={() => moveScene(index, -1)}
                      >
                        ↑
                      </button>
                      <button
                        type="button"
                        className="text-button"
                        aria-label={`Move scene ${index + 1} down`}
                        disabled={index === scenes.length - 1 || isReorderingScenes || isBusy}
                        onClick={() => moveScene(index, 1)}
                      >
                        ↓
                      </button>
                    </div>
                  </div>
                  <div className="scene-fields">
                    <label className="scene-heading-field">
                      Scene heading
                      <input
                        required
                        maxLength={160}
                        value={draft.heading}
                        onChange={(event) => updateSceneDraft(scene.id, 'heading', event.target.value)}
                      />
                    </label>
                    <label>
                      Location
                      <input
                        maxLength={160}
                        value={draft.location ?? ''}
                        onChange={(event) => updateSceneDraft(scene.id, 'location', event.target.value)}
                      />
                    </label>
                    <label>
                      Time of day
                      <input
                        maxLength={40}
                        placeholder="Day, night, dusk…"
                        value={draft.time_of_day ?? ''}
                        onChange={(event) => updateSceneDraft(scene.id, 'time_of_day', event.target.value)}
                      />
                    </label>
                    <label>
                      Characters
                      <input
                        maxLength={500}
                        placeholder="Separate names with commas"
                        value={draft.characters ?? ''}
                        onChange={(event) => updateSceneDraft(scene.id, 'characters', event.target.value)}
                      />
                    </label>
                    <label className="scene-beat-field">
                      Story beat
                      <textarea
                        required
                        maxLength={500}
                        value={draft.beat}
                        onChange={(event) => updateSceneDraft(scene.id, 'beat', event.target.value)}
                      />
                    </label>
                    <label className="scene-action-field">
                      Action and key moments
                      <textarea
                        value={draft.action ?? ''}
                        onChange={(event) => updateSceneDraft(scene.id, 'action', event.target.value)}
                      />
                    </label>
                  </div>
                  <div className="actions-row scene-actions">
                    <button
                      type="button"
                      className="secondary-button"
                      disabled={isBusy}
                      onClick={() => saveScene(scene.id)}
                    >
                      {savingSceneIds.has(scene.id) ? 'Saving…' : 'Save scene'}
                    </button>
                    <button
                      type="button"
                      className="text-button danger-button"
                      disabled={isBusy || isReorderingScenes}
                      onClick={() => removeScene(scene.id)}
                    >
                      {deletingSceneIds.has(scene.id) ? 'Deleting…' : 'Delete scene'}
                    </button>
                  </div>
                </li>
              );
            })}
          </ol>
        )}
      </section>
    </main>
  );
}
