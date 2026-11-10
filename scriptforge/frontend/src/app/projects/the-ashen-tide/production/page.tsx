const checklist = [
  'Location scout: coastal botanical archive and lighthouse',
  'Cast considerations: Mara, Elias, Nia, and the council elder',
  'Props and period details: 1975 woodland maps, archive boxes, cargo radio equipment',
  'Storyboard start: establishing aerial views of the town and the floodline',
];

const shotPlan = [
  { title: 'Opening shot', detail: 'Slow crane over the garden reveals the flood-lost archive beneath the vines.' },
  { title: 'Midpoint visual', detail: 'High-contrast close-up of the ledger page catching the storm-lantern glow.' },
  { title: 'Climax', detail: 'Long tracking shot through the lighthouse as the town hears the truth.' },
];

export default function ProductionPage() {
  return (
    <main className="page-shell">
      <header className="section-header">
        <div>
          <p className="eyebrow">Project workspace</p>
          <h1>Production planning</h1>
        </div>
        <nav className="workspace-nav">
          <a href="/projects/the-ashen-tide/story">Story</a>
          <a href="/projects/the-ashen-tide/screenplay">Screenplay</a>
          <a href="/projects/the-ashen-tide/production" className="active">Production</a>
        </nav>
      </header>

      <section className="panel-grid">
        <div className="panel">
          <h2>Production checklist</h2>
          <ul className="check-list">
            {checklist.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>

        <div className="panel">
          <h2>Shot planning</h2>
          <div className="stack-list">
            {shotPlan.map((shot) => (
              <article key={shot.title} className="story-field">
                <h3>{shot.title}</h3>
                <p>{shot.detail}</p>
              </article>
            ))}
          </div>
        </div>
      </section>
    </main>
  );
}
