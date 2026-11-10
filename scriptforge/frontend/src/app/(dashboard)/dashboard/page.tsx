'use client';

import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';

import { api, Project } from '@/lib/api';

function stageLabel(status: string) {
  return status.replaceAll('-', ' ');
}

export default function DashboardPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    api.listProjects()
      .then(setProjects)
      .catch((requestError: unknown) => {
        setError(requestError instanceof Error ? requestError.message : 'Dashboard data could not be loaded.');
      })
      .finally(() => setIsLoading(false));
  }, []);

  const stats = useMemo(() => [
    { label: 'Total projects', value: projects.length },
    { label: 'In development', value: projects.filter((project) => project.status === 'story-development').length },
    { label: 'Pre-production', value: projects.filter((project) => project.status === 'production-planning').length },
    { label: 'Completed', value: projects.filter((project) => project.status === 'completed').length },
  ], [projects]);

  return (
    <main className="page-shell dashboard-page">
      <header className="section-header">
        <div>
          <p className="eyebrow">Dashboard</p>
          <h1>Creative overview</h1>
        </div>
        <Link href="/projects/new" className="primary-button inline-link">New project</Link>
      </header>

      {error && <p className="form-error" role="alert">{error}</p>}
      <section className="stats-grid">
        {stats.map((item) => (
          <article key={item.label} className="stat-card">
            <span>{item.label}</span>
            <strong>{isLoading ? '—' : item.value}</strong>
          </article>
        ))}
      </section>

      <section className="panel-grid">
        <div className="panel">
          <h2>Recent projects</h2>
          {isLoading ? <p className="muted-copy">Loading projects…</p> : projects.length === 0 ? (
            <div className="empty-state">
              <p>No projects yet. Create one to start developing your story.</p>
              <Link href="/projects/new">Create a project</Link>
            </div>
          ) : (
            <div className="stack-list">
              {projects.slice(0, 5).map((project) => (
                <article key={project.id} className="project-row">
                  <div>
                    <Link href={`/projects/${project.id}/story`} className="project-title-link">
                      {project.title}
                    </Link>
                    <small>{stageLabel(project.status)}</small>
                  </div>
                  <span className="tag">{project.production_type.replaceAll('-', ' ')}</span>
                </article>
              ))}
            </div>
          )}
        </div>

        <div className="panel">
          <h2>Development workflow</h2>
          <ul className="check-list">
            <li>Develop the logline, premise, theme, and synopsis.</li>
            <li>Build character goals, needs, fears, and arcs.</li>
            <li>Move from story foundations into screenplay and production planning.</li>
          </ul>
        </div>
      </section>
    </main>
  );
}
