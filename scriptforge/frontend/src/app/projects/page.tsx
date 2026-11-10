'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';

import { api, Project } from '@/lib/api';

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    api.listProjects()
      .then(setProjects)
      .catch((requestError: unknown) => {
        setError(requestError instanceof Error ? requestError.message : 'Projects could not be loaded.');
      })
      .finally(() => setIsLoading(false));
  }, []);

  return (
    <main className="page-shell">
      <header className="section-header">
        <div>
          <p className="eyebrow">My projects</p>
          <h1>Project library</h1>
        </div>
        <Link href="/projects/new" className="primary-button inline-link">Create new</Link>
      </header>

      {error && <p className="form-error" role="alert">{error}</p>}
      {isLoading ? (
        <p className="muted-copy">Loading projects…</p>
      ) : projects.length === 0 ? (
        <section className="panel empty-state">
          <h2>No projects yet</h2>
          <p>Create a project to begin shaping its story and production workflow.</p>
          <Link href="/projects/new" className="primary-button inline-link">Create your first project</Link>
        </section>
      ) : (
        <section className="project-list">
          {projects.map((project) => (
            <article key={project.id} className="panel project-card">
              <div className="project-topline">
                <h2>{project.title}</h2>
                <span className="tag">{project.status.replaceAll('-', ' ')}</span>
              </div>
              <p>{project.description || project.logline || 'No project description yet.'}</p>
              <div className="meta-row">
                <span>{project.production_type.replaceAll('-', ' ')}</span>
                <span>{project.genre}{project.subgenre ? ` · ${project.subgenre}` : ''}</span>
                <span>{project.expected_duration || 'Duration not set'}</span>
              </div>
              <div className="actions-row">
                <Link href={`/projects/${project.id}/story`}>Open workspace</Link>
                <Link href={`/projects/${project.id}/screenplay`}>Screenplay</Link>
                <Link href={`/projects/${project.id}/production`}>Production</Link>
              </div>
            </article>
          ))}
        </section>
      )}
    </main>
  );
}
