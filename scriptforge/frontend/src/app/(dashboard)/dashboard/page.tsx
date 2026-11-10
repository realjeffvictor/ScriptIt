const stats = [
  { label: 'Total projects', value: 24 },
  { label: 'In development', value: 12 },
  { label: 'Pre-production', value: 6 },
  { label: 'Completed', value: 7 },
];

const projects = [
  { title: 'The Ashen Tide', stage: 'Story development', progress: 72 },
  { title: 'Glass Horizon', stage: 'Script draft', progress: 54 },
  { title: 'Night Signals', stage: 'Production planning', progress: 86 },
];

const workflow = [
  { name: 'Story development', status: 'Active', detail: 'Logline, premise, theme, synopsis' },
  { name: 'Characters', status: 'Needs review', detail: 'Arc, motivations, relationship map' },
  { name: 'Screenplay', status: 'Drafting', detail: 'Act structure and scene planning' },
  { name: 'Production', status: 'Ready', detail: 'Shot list and storyboards' },
];

export default function DashboardPage() {
  return (
    <main className="page-shell dashboard-page">
      <header className="section-header">
        <div>
          <p className="eyebrow">Dashboard</p>
          <h1>Creative overview</h1>
        </div>
        <a href="/projects/new" className="primary-button inline-link">New project</a>
      </header>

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
          <h2>Project pipeline</h2>
          <div className="stack-list">
            {projects.map((project) => (
              <article key={project.title} className="project-row">
                <div>
                  <strong>{project.title}</strong>
                  <small>{project.stage}</small>
                </div>
                <div className="progress-wrap">
                  <div className="progress-bar"><span style={{ width: `${project.progress}%` }} /></div>
                  <small>{project.progress}%</small>
                </div>
              </article>
            ))}
          </div>
        </div>

        <div className="panel">
          <h2>AI recommendations</h2>
          <ul className="check-list">
            <li>Strengthen the antagonist’s active objective in Act II.</li>
            <li>Clarify the protagonist’s emotional need before the midpoint.</li>
            <li>Align historical details with the 1975 setting and regional context.</li>
          </ul>
        </div>
      </section>

      <section className="panel">
        <h2>Active workflow stages</h2>
        <div className="workflow-grid">
          {workflow.map((item) => (
            <article key={item.name} className="workflow-card">
              <div className="workflow-head">
                <h3>{item.name}</h3>
                <span className="tag">{item.status}</span>
              </div>
              <p>{item.detail}</p>
            </article>
          ))}
        </div>
      </section>
    </main>
  );
}
