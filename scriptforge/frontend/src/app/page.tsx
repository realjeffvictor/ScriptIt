const stats = [
  { label: 'Total projects', value: '24' },
  { label: 'In development', value: '12' },
  { label: 'Pre-production', value: '6' },
  { label: 'Completed', value: '7' },
];

const workflow = [
  'Story development',
  'Character and world design',
  'Screenplay drafting',
  'Production planning',
  'Shot list and storyboard',
];

export default function HomePage() {
  return (
    <main className="page-shell">
      <section className="hero">
        <div>
          <p className="eyebrow">Creative workspace</p>
          <h1>ScriptForge</h1>
          <p className="subhead">
            Build stories, shape screenplays, and prepare production from one collaborative platform.
          </p>
        </div>
        <button className="primary-button">New project</button>
      </section>

      <section className="stats-grid">
        {stats.map((item) => (
          <article key={item.label} className="stat-card">
            <span>{item.label}</span>
            <strong>{item.value}</strong>
          </article>
        ))}
      </section>

      <section className="panel-grid">
        <div className="panel">
          <h2>Development workflow</h2>
          <ul>
            {workflow.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ul>
        </div>

        <div className="panel">
          <h2>Project focus</h2>
          <p>
            Story foundation, character arcs, synopsis validation, and production-ready structure all
            stay connected for the writer and collaborators.
          </p>
          <div className="actions-row" style={{ marginTop: '18px' }}>
            <a href="/dashboard">Open dashboard</a>
            <a href="/projects/new">Create project</a>
          </div>
        </div>
      </section>
    </main>
  );
}
