'use client';

import { FormEvent, useEffect, useState } from 'react';
import Link from 'next/link';

import { api, ProductionChecklistItem, Project } from '@/lib/api';

type ProductionDraft = {
  production_overview: string;
  shot_list: string;
  storyboard_notes: string;
};

export default function ProductionPage({ params }: { params: { projectId: string } }) {
  const projectId = Number(params.projectId);
  const [project, setProject] = useState<Project | null>(null);
  const [checklist, setChecklist] = useState<ProductionChecklistItem[]>([]);
  const [newTask, setNewTask] = useState('');
  const [isAddingTask, setIsAddingTask] = useState(false);
  const [updatingTaskIds, setUpdatingTaskIds] = useState<Set<number>>(new Set());
  const [deletingTaskIds, setDeletingTaskIds] = useState<Set<number>>(new Set());
  const [productionDraft, setProductionDraft] = useState<ProductionDraft>({
    production_overview: '',
    shot_list: '',
    storyboard_notes: '',
  });
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    Promise.all([api.getProject(projectId), api.listProductionChecklist(projectId)])
      .then(([loadedProject, loadedChecklist]) => {
        setProject(loadedProject);
        setChecklist(loadedChecklist);
        setProductionDraft({
          production_overview: loadedProject.production_overview ?? '',
          shot_list: loadedProject.shot_list ?? '',
          storyboard_notes: loadedProject.storyboard_notes ?? '',
        });
      })
      .catch((requestError: unknown) => {
        setError(requestError instanceof Error ? requestError.message : 'Project could not be loaded.');
      });
  }, [projectId]);

  async function addChecklistItem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const task = newTask.trim();
    if (!task) return;
    setError('');
    setNotice('');
    setIsAddingTask(true);
    try {
      const savedItem = await api.createProductionChecklistItem(projectId, task);
      setChecklist((current) => [...current, savedItem]);
      setNewTask('');
      setNotice('Checklist item added.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Checklist item could not be added.');
    } finally {
      setIsAddingTask(false);
    }
  }

  async function toggleChecklistItem(item: ProductionChecklistItem) {
    setError('');
    setNotice('');
    setUpdatingTaskIds((current) => new Set(current).add(item.id));
    try {
      const savedItem = await api.updateProductionChecklistItem(projectId, item.id, {
        completed: !item.completed,
      });
      setChecklist((current) => current.map((entry) => entry.id === savedItem.id ? savedItem : entry));
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Checklist item could not be updated.');
    } finally {
      setUpdatingTaskIds((current) => {
        const next = new Set(current);
        next.delete(item.id);
        return next;
      });
    }
  }

  async function removeChecklistItem(itemId: number) {
    setError('');
    setNotice('');
    setDeletingTaskIds((current) => new Set(current).add(itemId));
    try {
      await api.deleteProductionChecklistItem(projectId, itemId);
      setChecklist((current) => current.filter((item) => item.id !== itemId));
      setNotice('Checklist item removed.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Checklist item could not be removed.');
    } finally {
      setDeletingTaskIds((current) => {
        const next = new Set(current);
        next.delete(itemId);
        return next;
      });
    }
  }

  async function saveProduction(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!project) return;
    setError('');
    setNotice('');
    setIsSaving(true);

    try {
      const savedProject = await api.updateProject(project.id, productionDraft);
      setProject(savedProject);
      setNotice('Production notes saved.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Production notes could not be saved.');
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
          <h1>Production workspace</h1>
        </div>
        <nav className="workspace-nav" aria-label="Project workflow">
          <Link href={`/projects/${project.id}/story`}>Story</Link>
          <Link href={`/projects/${project.id}/screenplay`}>Screenplay</Link>
          <Link href={`/projects/${project.id}/production`} className="active">Production</Link>
        </nav>
      </header>

      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="form-success" role="status">{notice}</p>}

      <section className="panel-grid two-up">
        <div className="panel">
          <h2>Production planning</h2>
          <form className="project-form" onSubmit={saveProduction}>
            <label>
              Production overview
              <textarea
                value={productionDraft.production_overview}
                onChange={(event) => setProductionDraft((current) => ({
                  ...current,
                  production_overview: event.target.value,
                }))}
              />
            </label>
            <label>
              Shot list
              <textarea
                value={productionDraft.shot_list}
                onChange={(event) => setProductionDraft((current) => ({
                  ...current,
                  shot_list: event.target.value,
                }))}
              />
            </label>
            <label>
              Storyboard notes
              <textarea
                value={productionDraft.storyboard_notes}
                onChange={(event) => setProductionDraft((current) => ({
                  ...current,
                  storyboard_notes: event.target.value,
                }))}
              />
            </label>
            <button type="submit" className="primary-button" disabled={isSaving}>
              {isSaving ? 'Saving…' : 'Save production plan'}
            </button>
          </form>
        </div>

        <div className="panel">
          <h2>Project production context</h2>
          <p><strong>Format:</strong> {project.production_type.replaceAll('-', ' ')}</p>
          <p><strong>Genre:</strong> {project.genre}{project.subgenre ? ` · ${project.subgenre}` : ''}</p>
          <p><strong>Duration:</strong> {project.expected_duration || 'Not set'}</p>
          <p><strong>Setting:</strong> {project.setting || 'Not set'}{project.historical_period ? ` · ${project.historical_period}` : ''}</p>
          <p className="muted-copy">Capture your production context, coverage wants, and visual references here so the plan travels with the project.</p>
        </div>
      </section>

      <section className="panel checklist-panel" aria-labelledby="checklist-title">
        <div className="checklist-heading">
          <div>
            <h2 id="checklist-title">Production checklist</h2>
            <p className="muted-copy">
              {checklist.filter((item) => item.completed).length} of {checklist.length} tasks complete
            </p>
          </div>
        </div>

        <form className="checklist-add-form" onSubmit={addChecklistItem}>
          <label className="visually-hidden" htmlFor="new-production-task">New checklist task</label>
          <input
            id="new-production-task"
            value={newTask}
            maxLength={200}
            placeholder="Add a production task"
            onChange={(event) => setNewTask(event.target.value)}
            required
          />
          <button type="submit" className="secondary-button" disabled={isAddingTask || !newTask.trim()}>
            {isAddingTask ? 'Adding…' : 'Add task'}
          </button>
        </form>

        {checklist.length === 0 ? (
          <p className="muted-copy checklist-empty">No production tasks yet. Add a task to start your checklist.</p>
        ) : (
          <ul className="checklist-list">
            {checklist.map((item) => (
              <li key={item.id} className="checklist-item">
                <label className={item.completed ? 'checklist-task completed' : 'checklist-task'}>
                  <input
                    type="checkbox"
                    checked={item.completed}
                    disabled={updatingTaskIds.has(item.id) || deletingTaskIds.has(item.id)}
                    onChange={() => toggleChecklistItem(item)}
                  />
                  <span>{item.task}</span>
                </label>
                <button
                  type="button"
                  className="text-button danger-button"
                  aria-label={`Remove ${item.task}`}
                  disabled={updatingTaskIds.has(item.id) || deletingTaskIds.has(item.id)}
                  onClick={() => removeChecklistItem(item.id)}
                >
                  {deletingTaskIds.has(item.id) ? 'Removing…' : 'Remove'}
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
