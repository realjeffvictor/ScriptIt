import Link from 'next/link';

export default function ScreenplayComingLaterPage({ params }: { params: { projectId: string } }) {
  return (
    <main className="page-shell">
      <section className="panel empty-state coming-later-card">
        <p className="eyebrow">Later phase</p>
        <h1>Screenplay</h1>
        <p>Screenplay development is intentionally not part of Phase 1. Continue shaping your story bible first.</p>
        <Link href={`/projects/${params.projectId}/story`} className="primary-button inline-link">Back to Story Development</Link>
      </section>
    </main>
  );
}
