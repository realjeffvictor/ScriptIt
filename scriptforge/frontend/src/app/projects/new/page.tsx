const genres = ['Drama', 'Thriller', 'Fantasy', 'Comedy', 'Historical'];
const productionTypes = ['Feature Film', 'Television Series', 'Short Film', 'Documentary'];

export default function NewProjectPage() {
  return (
    <main className="page-shell small-shell">
      <header className="section-header">
        <div>
          <p className="eyebrow">New Project</p>
          <h1>Define the story foundation</h1>
        </div>
      </header>

      <section className="panel form-panel">
        <form className="project-form">
          <label>
            Project title
            <input defaultValue="The Ashen Tide" />
          </label>
          <label>
            Description
            <textarea defaultValue="A grieving botanist uncovers a buried eco-mystery while a coastal town hides a decades-old conspiracy." />
          </label>

          <div className="two-col">
            <label>
              Production type
              <select defaultValue="Feature Film">
                {productionTypes.map((type) => (
                  <option key={type}>{type}</option>
                ))}
              </select>
            </label>
            <label>
              Genre
              <select defaultValue="Drama">
                {genres.map((genre) => (
                  <option key={genre}>{genre}</option>
                ))}
              </select>
            </label>
          </div>

          <div className="two-col">
            <label>
              Expected duration
              <input defaultValue="110 minutes" />
            </label>
            <label>
              Language
              <input defaultValue="English" />
            </label>
          </div>

          <label>
            Story setting
            <input defaultValue="Northern coastal town, 1975" />
          </label>

          <div className="two-col">
            <label>
              Target audience
              <input defaultValue="Adult fiction audience" />
            </label>
            <label>
              Status
              <select defaultValue="Story development">
                <option>Story development</option>
                <option>Screenplay drafting</option>
                <option>Production planning</option>
              </select>
            </label>
          </div>

          <button type="button" className="primary-button">Create project</button>
        </form>
      </section>
    </main>
  );
}
