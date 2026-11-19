'use client';

import Link from 'next/link';
import { useCallback, useEffect, useMemo, useState } from 'react';

import { api, Project } from '@/lib/api';

function label(value: string) {
  return value.replaceAll('-', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export default function DashboardPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busyProject, setBusyProject] = useState<number | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadProjects = useCallback(async () => {
    setError('');
    setLoading(true);
    try {
      setProjects(await api.listProjects(showArchived));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Projects could not be loaded.');
    } finally {
      setLoading(false);
    }
  }, [showArchived]);

  useEffect(() => { void loadProjects(); }, [loadProjects]);

  const activeProjects = projects.filter((project) => !project.archived);
  const archivedProjects = projects.filter((project) => project.archived);
  const recentlyOpened = [...activeProjects]
    .filter((project) => project.last_opened_at)
    .sort((a, b) => Date.parse(b.last_opened_at!) - Date.parse(a.last_opened_at!))
    .slice(0, 4);
  const stageCounts = useMemo(() => {
    const stages = new Map<string, number>();
    activeProjects.forEach((project) => {
      const stage = project.status || 'story-development';
      stages.set(stage, (stages.get(stage) || 0) + 1);
    });
    const result: Array<[string, number]> = [];
    stages.forEach((count, stage) => result.push([stage, count]));
    return result;
  }, [activeProjects]);

  async function duplicate(project: Project) {
    setBusyProject(project.id);
    setError('');
    setNotice('');
    try {
      const copy = await api.duplicateProject(project.id);
      setProjects((current) => [copy, ...current]);
      setNotice(`Created “${copy.title}”.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Project could not be duplicated.');
    } finally {
      setBusyProject(null);
    }
  }

  async function archive(project: Project) {
    setBusyProject(project.id);
    setError('');
    try {
      await api.updateProject(project.id, { archived: !project.archived });
      setNotice(project.archived ? 'Project restored.' : 'Project archived.');
      await loadProjects();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Project could not be updated.');
    } finally {
      setBusyProject(null);
    }
  }

  async function remove(project: Project) {
    if (!window.confirm(`Permanently delete “${project.title}” and its story data? This cannot be undone.`)) return;
    setBusyProject(project.id);
    setError('');
    try {
      await api.deleteProject(project.id);
      setProjects((current) => current.filter((item) => item.id !== project.id));
      setNotice('Project and its story data deleted.');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Project could not be deleted.');
    } finally {
      setBusyProject(null);
    }
  }

  function projectCard(project: Project) {
    const blocked = busyProject === project.id;
    return (
      <article className="project-card phase1-project-card" key={project.id}>
        <div className="project-card-top">
          <div className="project-monogram">{project.title.trim().slice(0, 1).toUpperCase()}</div>
          <span className="tag">{label(project.production_type)}</span>
        </div>
        <div className="project-card-copy">
          <p className="eyebrow">{project.genres.join(' · ') || project.genre}</p>
          <h3><Link href={`/projects/${project.id}/story`}>{project.title}</Link></h3>
          <p className="project-description">{project.description || project.logline || 'Add a description or logline to introduce this project.'}</p>
        </div>
        <div className="project-card-meta">
          <span>{project.expected_duration || (project.production_type === 'television-series' ? 'Episode length not set' : 'Duration not set')}</span>
          <span>{project.production_scale || 'Scale not set'}</span>
        </div>
        <div className="project-progress">
          <div><span>Story development</span><strong>{project.progress}%</strong></div>
          <div className="progress-bar" role="progressbar" aria-valuenow={project.progress} aria-valuemin={0} aria-valuemax={100}>
            <span style={{ width: `${project.progress}%` }} />
          </div>
        </div>
        <div className="project-card-actions">
          <Link className="primary-button inline-link" href={`/projects/${project.id}/story`}>Open project</Link>
          <button type="button" className="text-button" disabled={blocked} onClick={() => duplicate(project)}>
            {blocked ? 'Working…' : 'Duplicate'}
          </button>
          <button type="button" className="text-button" disabled={blocked} onClick={() => archive(project)}>
            {project.archived ? 'Restore' : 'Archive'}
          </button>
          <button type="button" className="text-button danger-button" disabled={blocked} onClick={() => remove(project)}>
            Delete
          </button>
        </div>
      </article>
    );
  }

  return (
    <div className="page-shell dashboard-page">
      <header className="section-header dashboard-heading">
        <div>
          <p className="eyebrow">Writer&apos;s room</p>
          <h1>Your projects</h1>
          <p className="muted-copy">A clear view of every story in development. Your work stays yours.</p>
        </div>
        <Link href="/projects/new" className="primary-button inline-link">＋ New project</Link>
      </header>

      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="form-success" role="status">{notice}</p>}

      <section className="stats-grid phase1-stats">
        <article className="stat-card"><span>Total projects</span><strong>{loading ? '—' : activeProjects.length}</strong></article>
        <article className="stat-card"><span>In story development</span><strong>{loading ? '—' : activeProjects.filter((item) => item.status === 'story-development').length}</strong></article>
        <article className="stat-card"><span>Approved story bibles</span><strong>{loading ? '—' : activeProjects.filter((item) => item.progress === 100).length}</strong></article>
      </section>

      <section className="dashboard-insights">
        <article className="panel recent-panel">
          <div className="panel-heading-row"><div><p className="eyebrow">Pick up where you left off</p><h2>Recently opened</h2></div></div>
          {loading ? <p className="muted-copy">Loading recent projects…</p> : recentlyOpened.length ? (
            <div className="recent-list">
              {recentlyOpened.map((project) => (
                <Link key={project.id} href={`/projects/${project.id}/story`} className="recent-project">
                  <span className="project-monogram small-monogram">{project.title.slice(0, 1).toUpperCase()}</span>
                  <span><strong>{project.title}</strong><small>{label(project.production_type)} · {project.genres.join(', ') || project.genre}</small></span>
                  <span aria-hidden="true">→</span>
                </Link>
              ))}
            </div>
          ) : <p className="muted-copy">Opened projects will appear here.</p>}
        </article>
        <article className="panel stage-panel">
          <p className="eyebrow">Portfolio</p>
          <h2>Projects by stage</h2>
          {stageCounts.length ? stageCounts.map(([stage, count]) => (
            <div className="stage-count" key={stage}><span>{label(stage)}</span><strong>{count}</strong></div>
          )) : <p className="muted-copy">Your projects are at the beginning of their development journey.</p>}
          <div className="stage-count locked-stage"><span>Later stages</span><strong>Coming in a later phase</strong></div>
        </article>
      </section>

      <section className="project-gallery-section">
        <div className="project-gallery-header">
          <div><p className="eyebrow">Your slate</p><h2>{showArchived ? 'All projects' : 'Active projects'}</h2></div>
          <button className="text-button" type="button" onClick={() => setShowArchived((value) => !value)}>
            {showArchived ? 'Hide archived projects' : 'Include archived projects'}
          </button>
        </div>
        {loading ? <div className="panel"><p className="muted-copy">Loading your projects…</p></div> : (
          <div className="project-grid">
            {activeProjects.map(projectCard)}
            {showArchived && archivedProjects.map(projectCard)}
          </div>
        )}
        {!loading && projects.length === 0 && (
          <section className="panel empty-state">
            <p className="eyebrow">A blank page</p>
            <h2>Start with a story</h2>
            <p>Create a project to shape a logline, characters, and story bible with your own creative authority.</p>
            <Link href="/projects/new" className="primary-button inline-link">Create your first project</Link>
          </section>
        )}
      </section>
    </div>
  );
}
