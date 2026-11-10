'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';

import { api, Project } from '@/lib/api';

export default function ScreenplayPage({ params }: { params: { projectId: string } }) {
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
          <h1>Screenplay workspace</h1>
        </div>
        <nav className="workspace-nav" aria-label="Project workflow">
          <Link href={`/projects/${project.id}/story`}>Story</Link>
          <Link href={`/projects/${project.id}/screenplay`} className="active">Screenplay</Link>
          <Link href={`/projects/${project.id}/production`}>Production</Link>
        </nav>
      </header>
      <section className="panel">
        <h2>Story foundation</h2>
        <p><strong>Logline:</strong> {project.logline || 'Not written yet.'}</p>
        <p><strong>Premise:</strong> {project.premise || 'Not written yet.'}</p>
        <p className="muted-copy">
          Screenplay drafting and scene persistence are not connected yet. Your saved story foundation is shown here as the source for that next workflow.
        </p>
        <Link href={`/projects/${project.id}/story`}>Edit story foundation</Link>
      </section>
    </main>
  );
}
