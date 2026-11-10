const storyFields = [
  { label: 'Logline', value: 'When a grieving botanist discovers a hidden coastal archive, she must uncover the truth behind her brother’s disappearance before the town rewrites its history.' },
  { label: 'Premise', value: 'The story explores grief, ecological stewardship, and the cost of protecting a truth that threatens an entire community.' },
  { label: 'Theme', value: 'Truth is often buried beneath the stories we tell ourselves to survive.' },
  { label: 'Synopsis', value: 'After a flood uncovers a sealed archive beneath the town botanical gardens, Mara Bell begins tracing her brother’s last journey. As she digs into the town’s past, she confronts the hidden role the local council played in a decades-old environmental cover-up.' },
];

const characters = [
  { name: 'Mara Bell', role: 'Protagonist', arc: 'From guilt-driven isolation to accountable leadership' },
  { name: 'Elias Ford', role: 'Antagonist', arc: 'Protective authority who believes silence preserves order' },
  { name: 'Nia Sol', role: 'Witness', arc: 'Challenges the town’s memory and reveals buried truth' },
];

export default function StoryPage() {
  return (
    <main className="page-shell">
      <header className="section-header">
        <div>
          <p className="eyebrow">Project workspace</p>
          <h1>The Ashen Tide</h1>
        </div>
        <nav className="workspace-nav">
          <a href="/projects/the-ashen-tide/story" className="active">Story</a>
          <a href="/projects/the-ashen-tide/screenplay">Screenplay</a>
          <a href="/projects/the-ashen-tide/production">Production</a>
        </nav>
      </header>

      <section className="panel-grid two-up">
        <div className="panel">
          <h2>Story development</h2>
          <div className="stack-list">
            {storyFields.map((field) => (
              <article key={field.label} className="story-field">
                <h3>{field.label}</h3>
                <p>{field.value}</p>
              </article>
            ))}
          </div>
        </div>

        <div className="panel">
          <h2>Character development</h2>
          <div className="stack-list">
            {characters.map((character) => (
              <article key={character.name} className="character-card">
                <h3>{character.name}</h3>
                <p>{character.role}</p>
                <small>{character.arc}</small>
              </article>
            ))}
          </div>
        </div>
      </section>
    </main>
  );
}
