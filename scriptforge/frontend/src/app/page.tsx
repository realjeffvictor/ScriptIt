import Link from 'next/link';

export default function HomePage() {
  return (
    <main className="page-shell">
      <section className="hero">
        <div>
          <p className="eyebrow">Creative workspace</p>
          <h1>ScriptForge</h1>
          <p className="subhead">
            Develop story foundations and characters, then take your projects toward production.
            Your creative decisions stay yours.
          </p>
        </div>
        <Link href="/projects/new" className="primary-button inline-link">New project</Link>
      </section>

      <section className="panel-grid">
        <article className="panel">
          <h2>Continue working</h2>
          <p>Open the dashboard to see your saved projects and development stages.</p>
          <div className="actions-row">
            <Link href="/dashboard">Open dashboard</Link>
            <Link href="/projects">Browse projects</Link>
          </div>
        </article>
        <article className="panel">
          <h2>Start with the story</h2>
          <p>Create a project, capture its setting and intended format, then save its logline, premise, theme, synopsis, and characters.</p>
          <Link href="/projects/new" className="text-link">Create a project</Link>
        </article>
      </section>
    </main>
  );
}
