'use client';

import Link from 'next/link';
import { FormEvent, useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';

import { api, ProductionType, ProjectInput } from '@/lib/api';

const genres = [
  'Action', 'Adventure', 'Comedy', 'Drama', 'Romance', 'Thriller', 'Psychological Thriller',
  'Horror', 'Science Fiction', 'Fantasy', 'Mystery', 'Crime', 'Historical', 'War', 'Western',
  'Musical', 'Family', 'Animation', 'Biography', 'Religious/Faith-based', 'Political', 'Social Realism',
];

const subgenres: Record<string, string[]> = {
  Action: ['Adventure action', 'Disaster', 'Martial arts', 'Military', 'Spy'],
  Adventure: ['Quest', 'Survival', 'Swashbuckler', 'Travel'],
  Comedy: ['Black comedy', 'Buddy comedy', 'Dark comedy', 'Romantic comedy', 'Satire'],
  Drama: ['Coming-of-age', 'Family drama', 'Historical drama', 'Legal drama', 'Medical drama'],
  Romance: ['Historical romance', 'Romantic comedy', 'Romantic drama'],
  Thriller: ['Conspiracy thriller', 'Crime thriller', 'Legal thriller', 'Psychological thriller'],
  'Psychological Thriller': ['Domestic', 'Paranoia', 'Psychological mystery'],
  Horror: ['Body horror', 'Found footage', 'Gothic', 'Psychological horror', 'Supernatural'],
  'Science Fiction': ['Cyberpunk', 'Dystopian', 'First contact', 'Space opera', 'Time travel'],
  Fantasy: ['Dark fantasy', 'Epic fantasy', 'Fairy tale', 'Magical realism'],
  Mystery: ['Cozy mystery', 'Detective mystery', 'Locked-room', 'Whodunit'],
  Crime: ['Detective', 'Gangster', 'Heist', 'Police procedural'],
  Historical: ['Historical adventure', 'Historical drama', 'Period romance'],
  War: ['Anti-war', 'Combat', 'Home-front drama'],
  Western: ['Contemporary western', 'Revisionist western', 'Spaghetti western'],
  Musical: ['Backstage musical', 'Jukebox musical', 'Musical drama'],
  Family: ['Family adventure', 'Family comedy', 'Holiday'],
  Animation: ['Anime', 'Stop-motion', 'Adult animation'],
  Biography: ['Historical biography', 'Music biography', 'Political biography'],
  Political: ['Political drama', 'Political satire', 'Political thriller'],
  'Social Realism': ['Community drama', 'Docudrama', 'Working-class drama'],
};

const durations: Record<ProductionType, string[]> = {
  'feature-film': ['70 minutes', '90 minutes', '100 minutes', '110 minutes', '120 minutes', '150 minutes', '180 minutes'],
  'television-series': ['15 minutes', '30 minutes', '45 minutes', '60 minutes'],
  'short-film': ['1 minute', '5 minutes', '10 minutes', '20 minutes', '30 minutes', '40 minutes'],
  documentary: ['5 minutes', '30 minutes', '60 minutes', '90 minutes', '120 minutes', '180 minutes'],
};

const initialProject: ProjectInput = {
  title: '',
  description: '',
  production_type: 'feature-film',
  genres: [],
  genre: '',
  subgenre: '',
  expected_duration: '90 minutes',
  language: 'English',
  target_audience: '',
  production_scale: 'independent',
  country: '',
  region: '',
  community: '',
  time_period: '',
  setting: '',
  historical_period: '',
  number_of_seasons: undefined,
  episodes_per_season: undefined,
  status: 'story-development',
};

export default function NewProjectPage() {
  const router = useRouter();
  const [project, setProject] = useState<ProjectInput>(initialProject);
  const [genreSearch, setGenreSearch] = useState('');
  const [customGenre, setCustomGenre] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const selectedGenres = project.genres ?? [];
  const genreOptions = useMemo(
    () => genres.filter((genre) => genre.toLowerCase().includes(genreSearch.toLowerCase())),
    [genreSearch],
  );
  const allSubgenres = selectedGenres.flatMap((genre) => subgenres[genre] || []);
  const currentSubgenres = allSubgenres.filter((value, index) => allSubgenres.indexOf(value) === index);

  function update<K extends keyof ProjectInput>(key: K, value: ProjectInput[K]) {
    setProject((current) => ({ ...current, [key]: value }));
  }

  function toggleGenre(genre: string) {
    const updated = selectedGenres.includes(genre)
      ? selectedGenres.filter((item) => item !== genre)
      : [...selectedGenres, genre];
    update('genres', updated);
    update('genre', updated.join(', '));
    if (!updated.includes(project.subgenre || '')) update('subgenre', '');
  }

  function addCustomGenre() {
    const value = customGenre.trim();
    if (value && !selectedGenres.some((genre) => genre.toLowerCase() === value.toLowerCase())) {
      const updated = [...selectedGenres, value];
      update('genres', updated);
      update('genre', updated.join(', '));
    }
    setCustomGenre('');
  }

  function changeProductionType(value: ProductionType) {
    update('production_type', value);
    update('expected_duration', durations[value][value === 'television-series' ? 2 : 1]);
  }

  async function createProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    setSaving(true);
    try {
      const created = await api.createProject({
        ...project,
        title: project.title.trim(),
        genres: selectedGenres,
        genre: selectedGenres.join(', '),
        setting: [project.country, project.region, project.community].filter(Boolean).join(', ') || null,
      });
      router.push(`/projects/${created.id}/story`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Project could not be created.');
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="page-shell small-shell new-project-page">
      <header className="section-header">
        <div><p className="eyebrow">New project · Step 1</p><h1>Set the scene</h1><p className="muted-copy">Start with the world and format. The story is yours to shape.</p></div>
      </header>
      <form className="project-form project-form-panel" onSubmit={createProject}>
        <section className="form-section">
          <p className="eyebrow">The project</p>
          <div className="form-field">
            <label htmlFor="project-title">Working title</label>
            <input id="project-title" required minLength={2} maxLength={200} value={project.title} onChange={(event) => update('title', event.target.value)} placeholder="A name to begin with" />
          </div>
          <div className="form-field">
            <label htmlFor="project-description">Description <span className="optional-label">Optional</span></label>
            <textarea id="project-description" rows={3} maxLength={10000} value={project.description ?? ''} onChange={(event) => update('description', event.target.value)} placeholder="A few words about what sparked this project" />
          </div>
          <div className="form-grid">
            <div className="form-field"><label htmlFor="production-type">Production type</label>
              <select id="production-type" value={project.production_type} onChange={(event) => changeProductionType(event.target.value as ProductionType)}>
                <option value="feature-film">Feature Film</option><option value="television-series">Television Series</option><option value="short-film">Short Film</option><option value="documentary">Documentary</option>
              </select>
            </div>
            <div className="form-field"><label htmlFor="project-language">Language</label><input id="project-language" value={project.language} onChange={(event) => update('language', event.target.value)} placeholder="e.g. English" /></div>
          </div>
        </section>

        <section className="form-section">
          <p className="eyebrow">Genre</p>
          <div className="form-field"><label htmlFor="genre-search">Search genres</label><input id="genre-search" value={genreSearch} onChange={(event) => setGenreSearch(event.target.value)} placeholder="Type to find a genre…" /></div>
          <div className="genre-choices" role="group" aria-label="Select one or more genres">
            {genreOptions.map((genre) => (
              <label className={`genre-choice ${selectedGenres.includes(genre) ? 'is-selected' : ''}`} key={genre}>
                <input type="checkbox" checked={selectedGenres.includes(genre)} onChange={() => toggleGenre(genre)} />
                <span>{genre}</span>
              </label>
            ))}
            {genreOptions.length === 0 && <span className="muted-copy">No matching genres. Add a custom genre below.</span>}
          </div>
          <div className="form-inline-add">
            <input aria-label="Custom genre" value={customGenre} onChange={(event) => setCustomGenre(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') { event.preventDefault(); addCustomGenre(); } }} placeholder="Add your own genre" />
            <button type="button" className="secondary-button" onClick={addCustomGenre}>Add genre</button>
          </div>
          {selectedGenres.length > 0 && <p className="selection-summary">Selected: {selectedGenres.join(' · ')}</p>}
          <div className="form-field subgenre-field"><label htmlFor="subgenre">Subgenre <span className="optional-label">Custom entries welcome</span></label>
            <input id="subgenre" list="subgenre-options" value={project.subgenre ?? ''} onChange={(event) => update('subgenre', event.target.value)} placeholder="Choose or enter a subgenre" />
            <datalist id="subgenre-options">{currentSubgenres.map((value) => <option key={value} value={value} />)}</datalist>
          </div>
        </section>

        <section className="form-section">
          <p className="eyebrow">Format and audience</p>
          <div className="form-grid">
            <div className="form-field"><label htmlFor="duration">Expected {project.production_type === 'television-series' ? 'episode duration' : 'duration'}</label>
              <input id="duration" list="duration-options" value={project.expected_duration ?? ''} onChange={(event) => update('expected_duration', event.target.value)} placeholder="Enter a duration" />
              <datalist id="duration-options">{durations[project.production_type].map((value) => <option key={value} value={value} />)}</datalist>
              <small>{project.production_type === 'short-film' ? 'Short film: 1–40 minutes.' : project.production_type === 'feature-film' ? 'Feature film: 70–180 minutes.' : project.production_type === 'documentary' ? 'Documentary: 5–180 minutes.' : 'Typical episode lengths: 15, 30, 45, or 60 minutes.'}</small>
            </div>
            {project.production_type === 'television-series' && <>
              <div className="form-field"><label htmlFor="seasons">Number of seasons</label><input id="seasons" type="number" min={1} max={100} value={project.number_of_seasons ?? ''} onChange={(event) => update('number_of_seasons', event.target.value ? Number(event.target.value) : undefined)} /></div>
              <div className="form-field"><label htmlFor="episodes">Episodes per season</label><input id="episodes" type="number" min={1} max={100} value={project.episodes_per_season ?? ''} onChange={(event) => update('episodes_per_season', event.target.value ? Number(event.target.value) : undefined)} /></div>
            </>}
            <div className="form-field"><label htmlFor="audience">Target audience</label><input id="audience" value={project.target_audience ?? ''} onChange={(event) => update('target_audience', event.target.value)} placeholder="e.g. family audiences, adults" /></div>
            <div className="form-field"><label htmlFor="scale">Intended production scale</label>
              <select id="scale" value={project.production_scale ?? ''} onChange={(event) => update('production_scale', event.target.value)}>
                <option value="independent">Independent</option><option value="low-budget">Low-budget</option><option value="medium">Medium</option><option value="large">Large</option>
              </select>
            </div>
          </div>
        </section>

        <section className="form-section">
          <p className="eyebrow">Setting</p>
          <div className="form-grid">
            <div className="form-field"><label htmlFor="country">Country</label><input id="country" value={project.country ?? ''} onChange={(event) => update('country', event.target.value)} /></div>
            <div className="form-field"><label htmlFor="region">Region</label><input id="region" value={project.region ?? ''} onChange={(event) => update('region', event.target.value)} /></div>
            <div className="form-field"><label htmlFor="community">City or community</label><input id="community" value={project.community ?? ''} onChange={(event) => update('community', event.target.value)} /></div>
            <div className="form-field"><label htmlFor="period">Time period or year</label><input id="period" value={project.time_period ?? ''} onChange={(event) => update('time_period', event.target.value)} placeholder="e.g. 1975, present day" /></div>
          </div>
        </section>
        {error && <p className="form-error" role="alert">{error}</p>}
        <div className="actions-row form-footer">
          <Link href="/dashboard" className="secondary-button inline-link">Cancel</Link>
          <button type="submit" className="primary-button" disabled={saving || selectedGenres.length === 0}>{saving ? 'Creating project…' : 'Create and develop story →'}</button>
        </div>
      </form>
    </div>
  );
}
