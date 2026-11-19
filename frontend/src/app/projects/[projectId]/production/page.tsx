import Link from 'next/link';

export default function ProductionComingLaterPage({ params }: { params: { projectId: string } }) {
  return (
    <main className="page-shell">
      <section className="panel empty-state coming-later-card">
        <p className="eyebrow">Later phase</p>
        <h1>Production planning</h1>
        <p>Pre-production tools are intentionally not part of Phase 1. Your current focus is story development.</p>
        <Link href={`/projects/${params.projectId}/story`} className="primary-button inline-link">Back to Story Development</Link>
      </section>
    </main>
  );
}
