'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';

import { api, Project } from '@/lib/api';

export default function ProductionPage({ params }: { params: { projectId: string } }) {
  const projectId = Number(params.projectId);
  const [project, setProject] = useState<Project | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api.getProject(projectId)
      .then(setProject)
      .catch((requestError: unknown) => {
        setError(requestError instanceof Error ? requestError.message : 'Project could not be loaded.');
      });
  }, [projectId]);

  if (error) return <main className="page-shell"><p className="form-error" role="alert">{error}</p></main>;
  if (!project) return <main className="page-shell"><p className="muted-copy">Loading project…</p></main>;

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
      <section className="panel">
        <h2>Project production context</h2>
        <p><strong>Format:</strong> {project.production_type.replaceAll('-', ' ')}</p>
        <p><strong>Genre:</strong> {project.genre}{project.subgenre ? ` · ${project.subgenre}` : ''}</p>
        <p><strong>Duration:</strong> {project.expected_duration || 'Not set'}</p>
        <p><strong>Setting:</strong> {project.setting || 'Not set'}{project.historical_period ? ` · ${project.historical_period}` : ''}</p>
        <p className="muted-copy">
          Breakdown, shot-list, and storyboard documents are not connected to persistent storage yet.
        </p>
      </section>
    </main>
  );
}
