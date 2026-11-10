'use client';

import { FormEvent, useState } from 'react';
import { useRouter } from 'next/navigation';

import { api, ProductionType, ProjectInput } from '@/lib/api';

const genres = [
  'Action',
  'Adventure',
  'Animation',
  'Biography',
  'Comedy',
  'Crime',
  'Documentary',
  'Drama',
  'Family',
  'Fantasy',
  'Historical',
  'Horror',
  'Musical',
  'Mystery',
  'Political',
  'Romance',
  'Science Fiction',
  'Social Realism',
  'Thriller',
  'War',
  'Western',
];

const durations: Record<ProductionType, string[]> = {
  'feature-film': ['70 minutes', '90 minutes', '100 minutes', '110 minutes', '120 minutes', '180 minutes'],
  'television-series': ['15 minutes', '30 minutes', '45 minutes', '60 minutes'],
  'short-film': ['1 minute', '5 minutes', '10 minutes', '20 minutes', '30 minutes', '40 minutes'],
  documentary: ['5 minutes', '30 minutes', '60 minutes', '90 minutes', '120 minutes', '180 minutes'],
};

const initialProject: ProjectInput = {
  title: '',
  description: '',
  production_type: 'feature-film',
  genre: 'Drama',
  subgenre: '',
  expected_duration: '110 minutes',
  language: 'English',
  setting: '',
  historical_period: '',
  target_audience: '',
  status: 'story-development',
  logline: '',
  premise: '',
  theme: '',
  synopsis: '',
};

export default function NewProjectPage() {
  const router = useRouter();
  const [project, setProject] = useState<ProjectInput>(initialProject);
  const [customGenre, setCustomGenre] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');

  function update<K extends keyof ProjectInput>(key: K, value: ProjectInput[K]) {
    setProject((current) => ({ ...current, [key]: value }));
  }

  async function submitProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    setIsSaving(true);
    try {
      const savedProject = await api.createProject({
        ...project,
        genre: customGenre.trim() || project.genre,
      });
      router.push(`/projects/${savedProject.id}/story`);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Project could not be saved.');
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <main className="page-shell small-shell">
      <header className="section-header">
        <div>
          <p className="eyebrow">New project</p>
          <h1>Define the story foundation</h1>
        </div>
      </header>

      <section className="panel form-panel">
        <form className="project-form" onSubmit={submitProject}>
          <label>
            Project title
            <input
              required
              maxLength={200}
              value={project.title}
              onChange={(event) => update('title', event.target.value)}
            />
          </label>
          <label>
            Description
            <textarea
              value={project.description ?? ''}
              onChange={(event) => update('description', event.target.value)}
            />
          </label>

          <div className="two-col">
            <label>
              Production type
              <select
                value={project.production_type}
                onChange={(event) => {
                  const productionType = event.target.value as ProductionType;
                  update('production_type', productionType);
                  update('expected_duration', durations[productionType][0]);
                }}
              >
                <option value="feature-film">Feature film</option>
                <option value="television-series">Television series</option>
                <option value="short-film">Short film</option>
                <option value="documentary">Documentary</option>
              </select>
            </label>
            <label>
              Genre
              <select
                value={customGenre ? 'custom' : project.genre}
                onChange={(event) => {
                  if (event.target.value === 'custom') {
                    setCustomGenre(' ');
                  } else {
                    setCustomGenre('');
                    update('genre', event.target.value);
                  }
                }}
              >
                {genres.map((genre) => <option key={genre} value={genre}>{genre}</option>)}
                <option value="custom">Custom genre</option>
              </select>
            </label>
          </div>
          {customGenre !== '' && (
            <label>
              Custom genre
              <input
                required
                value={customGenre.trimStart()}
                onChange={(event) => setCustomGenre(event.target.value)}
              />
            </label>
          )}

          <div className="two-col">
            <label>
              Subgenre
              <input
                value={project.subgenre ?? ''}
                onChange={(event) => update('subgenre', event.target.value)}
              />
            </label>
            <label>
              Expected duration
              <select
                value={project.expected_duration ?? ''}
                onChange={(event) => update('expected_duration', event.target.value)}
              >
                {durations[project.production_type].map((duration) => (
                  <option key={duration}>{duration}</option>
                ))}
                <option value="custom">Custom duration</option>
              </select>
            </label>
          </div>
          {project.expected_duration === 'custom' && (
            <label>
              Custom duration
              <input
                required
                placeholder="e.g. 25 minutes"
                onChange={(event) => update('expected_duration', event.target.value)}
              />
            </label>
          )}

          <div className="two-col">
            <label>
              Language
              <input
                value={project.language}
                onChange={(event) => update('language', event.target.value)}
              />
            </label>
            <label>
              Target audience
              <input
                value={project.target_audience ?? ''}
                onChange={(event) => update('target_audience', event.target.value)}
              />
            </label>
          </div>
          <label>
            Story setting, country, region, or community
            <input
              value={project.setting ?? ''}
              onChange={(event) => update('setting', event.target.value)}
            />
          </label>
          <label>
            Historical period or year
            <input
              value={project.historical_period ?? ''}
              onChange={(event) => update('historical_period', event.target.value)}
            />
          </label>

          <h2>Story foundation</h2>
          <label>
            Logline
            <textarea value={project.logline ?? ''} onChange={(event) => update('logline', event.target.value)} />
          </label>
          <label>
            Premise
            <textarea value={project.premise ?? ''} onChange={(event) => update('premise', event.target.value)} />
          </label>
          <label>
            Theme
            <textarea value={project.theme ?? ''} onChange={(event) => update('theme', event.target.value)} />
          </label>
          <label>
            Synopsis
            <textarea value={project.synopsis ?? ''} onChange={(event) => update('synopsis', event.target.value)} />
          </label>

          {error && <p className="form-error" role="alert">{error}</p>}
          <div className="actions-row">
            <button type="submit" className="primary-button" disabled={isSaving}>
              {isSaving ? 'Creating project…' : 'Create project'}
            </button>
            <a href="/projects">Cancel</a>
          </div>
        </form>
      </section>
    </main>
  );
}
