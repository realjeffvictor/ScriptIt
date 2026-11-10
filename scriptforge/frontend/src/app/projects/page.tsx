const projects = [
  {
    title: 'The Ashen Tide',
    type: 'Feature Film',
    genre: 'Psychological Thriller',
    stage: 'Story development',
  },
  {
    title: 'The Last Lantern',
    type: 'Short Film',
    genre: 'Drama',
    stage: 'Screenplay draft',
  },
  {
    title: 'Blue River',
    type: 'Television Series',
    genre: 'Crime',
    stage: 'Production planning',
  },
];

export default function ProjectsPage() {
  return (
    <main className="page-shell">
      <header className="section-header">
        <div>
          <p className="eyebrow">My Projects</p>
          <h1>Project library</h1>
        </div>
        <a href="/projects/new" className="primary-button inline-link">Create new</a>
      </header>

      <section className="project-list">
        {projects.map((project) => (
          <article key={project.title} className="panel project-card">
            <div className="project-topline">
              <h2>{project.title}</h2>
              <span className="tag">{project.stage}</span>
            </div>
            <div className="meta-row">
              <span>{project.type}</span>
              <span>{project.genre}</span>
            </div>
            <div className="actions-row">
              <a href={`/projects/${encodeURIComponent(project.title.toLowerCase().replace(/\s+/g, '-'))}/story`}>Open workspace</a>
              <a href="/projects/new">Duplicate</a>
            </div>
          </article>
        ))}
      </section>
    </main>
  );
}
