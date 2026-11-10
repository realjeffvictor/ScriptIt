const acts = [
  { title: 'Act I', detail: 'Mara returns to her coastal hometown to settle her brother’s estate and encounters a hidden botanical archive.' },
  { title: 'Act II', detail: 'Myth, memory, and official cover-up collide as the town’s leadership attempts to bury the truth.' },
  { title: 'Act III', detail: 'Mara turns the evidence into a public reckoning and chooses renewal over silence.' },
];

const scenes = [
  'Opening image: the flooded garden and the hidden archive',
  'Inciting incident: discovery of the sealed ledger',
  'Midpoint: the town’s secrets surface publicly',
  'Climax: the final confrontation in the lighthouse',
];

export default function ScreenplayPage() {
  return (
    <main className="page-shell">
      <header className="section-header">
        <div>
          <p className="eyebrow">Project workspace</p>
          <h1>Screenplay draft</h1>
        </div>
        <nav className="workspace-nav">
          <a href="/projects/the-ashen-tide/story">Story</a>
          <a href="/projects/the-ashen-tide/screenplay" className="active">Screenplay</a>
          <a href="/projects/the-ashen-tide/production">Production</a>
        </nav>
      </header>

      <section className="panel-grid">
        <div className="panel">
          <h2>Three-act structure</h2>
          <div className="stack-list">
            {acts.map((act) => (
              <article key={act.title} className="story-field">
                <h3>{act.title}</h3>
                <p>{act.detail}</p>
              </article>
            ))}
          </div>
        </div>

        <div className="panel">
          <h2>Scene plan</h2>
          <ul className="check-list">
            {scenes.map((scene) => (
              <li key={scene}>{scene}</li>
            ))}
          </ul>
        </div>
      </section>
    </main>
  );
}
