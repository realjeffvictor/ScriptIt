'use client';

import { FormEvent, useState } from 'react';
import { useRouter } from 'next/navigation';

import { api, ProductionType, ProjectInput, StoryContext, StoryField } from '@/lib/api';
import { StoryFieldAssistant } from '@/components/ai-assistant/story-bible-assistants';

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

const subgenresByGenre: Record<string, string[]> = {
  Action: ['Adventure action', 'Disaster', 'Martial arts', 'Military', 'Spy', 'Superhero'],
  Adventure: ['Quest', 'Survival', 'Swashbuckler', 'Travel'],
  Animation: ['Anime', 'Stop-motion', 'Family animation', 'Adult animation'],
  Biography: ['Autobiographical', 'Historical biography', 'Music biography', 'Political biography'],
  Comedy: ['Black comedy', 'Buddy comedy', 'Dark comedy', 'Romantic comedy', 'Satire', 'Slapstick'],
  Crime: ['Detective', 'Gangster', 'Heist', 'Legal crime', 'Police procedural'],
  Documentary: ['Biographical', 'Concert', 'Historical', 'Nature', 'Social issue', 'True crime'],
  Drama: ['Coming-of-age', 'Family drama', 'Historical drama', 'Legal drama', 'Melodrama', 'Medical drama'],
  Family: ['Coming-of-age', 'Family adventure', 'Family comedy', 'Holiday'],
  Fantasy: ['Dark fantasy', 'Epic fantasy', 'Fairy tale', 'Magical realism', 'Mythic'],
  Historical: ['Historical adventure', 'Historical drama', 'Period romance', 'War period'],
  Horror: ['Body horror', 'Found footage', 'Gothic', 'Monster', 'Psychological horror', 'Supernatural', 'Slasher'],
  Musical: ['Backstage musical', 'Jukebox musical', 'Musical drama'],
  Mystery: ['Cozy mystery', 'Detective mystery', 'Locked-room', 'Whodunit'],
  Political: ['Political drama', 'Political satire', 'Political thriller'],
  Romance: ['Historical romance', 'Romantic comedy', 'Romantic drama', 'Romantic fantasy'],
  'Science Fiction': ['Cyberpunk', 'Dystopian', 'First contact', 'Space opera', 'Time travel'],
  'Social Realism': ['Community drama', 'Docudrama', 'Political realism', 'Working-class drama'],
  Thriller: ['Conspiracy thriller', 'Crime thriller', 'Legal thriller', 'Psychological thriller', 'Suspense'],
  War: ['Anti-war', 'Combat', 'Home-front drama', 'Prisoner of war'],
  Western: ['Contemporary western', 'Revisionist western', 'Spaghetti western'],
};

const customGenreSubgenres = ['Coming-of-age', 'Family saga', 'Political', 'Satire', 'Survival'];

const targetAudiences = [
  'Children (12 and under)',
  'Teens (13–17)',
  'Young adults (18–24)',
  'Adults (25+)',
  'Family / all ages',
  'General audience',
  'Mature audiences (18+)',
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
  screenplay_outline: '',
  screenplay_notes: '',
  production_overview: '',
  shot_list: '',
  storyboard_notes: '',
};

export default function NewProjectPage() {
  const router = useRouter();
  const [project, setProject] = useState<ProjectInput>(initialProject);
  const [customGenre, setCustomGenre] = useState<string | null>(null);
  const [customSubgenre, setCustomSubgenre] = useState<string | null>(null);
  const [customAudience, setCustomAudience] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');

  function update<K extends keyof ProjectInput>(key: K, value: ProjectInput[K]) {
    setProject((current) => ({ ...current, [key]: value }));
  }
  const durationOptions = durations[project.production_type];
  const isPresetDuration = durationOptions.includes(project.expected_duration ?? '');
  const subgenreOptions = subgenresByGenre[customGenre === null ? project.genre : ''] ?? customGenreSubgenres;
  const storyContext: StoryContext = {
    title: project.title || null,
    production_type: project.production_type,
    genre: customGenre?.trim() || project.genre,
    subgenre: customSubgenre?.trim() || project.subgenre,
    setting: project.setting,
    historical_period: project.historical_period,
    target_audience: customAudience?.trim() || project.target_audience,
    logline: project.logline,
    premise: project.premise,
    theme: project.theme,
    synopsis: project.synopsis,
    existing_characters: [],
  };

  function applyStoryOption(field: StoryField, value: string) {
    update(field, value);
  }

  async function submitProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    setIsSaving(true);
    try {
      const savedProject = await api.createProject({
        ...project,
        genre: customGenre?.trim() || project.genre,
        subgenre: customSubgenre?.trim() || project.subgenre,
        target_audience: customAudience?.trim() || project.target_audience,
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
                value={customGenre !== null ? 'custom' : project.genre}
                onChange={(event) => {
                  if (event.target.value === 'custom') {
                    setCustomGenre('');
                  } else {
                    setCustomGenre(null);
                    update('genre', event.target.value);
                    setCustomSubgenre(null);
                    update('subgenre', '');
                  }
                }}
              >
                {genres.map((genre) => <option key={genre} value={genre}>{genre}</option>)}
                <option value="custom">Custom genre</option>
              </select>
            </label>
          </div>
          {customGenre !== null && (
            <label>
              Custom genre
              <input
                required
                value={customGenre}
                onChange={(event) => setCustomGenre(event.target.value)}
              />
            </label>
          )}

          <div className="two-col">
            <label>
              Subgenre
              <select
                value={customSubgenre !== null ? 'custom' : project.subgenre || ''}
                onChange={(event) => {
                  if (event.target.value === 'custom') {
                    setCustomSubgenre('');
                    update('subgenre', '');
                  } else {
                    setCustomSubgenre(null);
                    update('subgenre', event.target.value);
                  }
                }}
              >
                <option value="">Select a subgenre</option>
                {subgenreOptions.map((subgenre) => (
                  <option key={subgenre} value={subgenre}>{subgenre}</option>
                ))}
                <option value="custom">Custom subgenre</option>
              </select>
            </label>
            <label>
              Expected duration
              <select
                value={isPresetDuration ? project.expected_duration ?? '' : 'custom'}
                onChange={(event) => update('expected_duration', event.target.value === 'custom' ? '' : event.target.value)}
              >
                {durationOptions.map((duration) => (
                  <option key={duration}>{duration}</option>
                ))}
                <option value="custom">Custom duration</option>
              </select>
            </label>
          </div>
          {customSubgenre !== null && (
            <label>
              Custom subgenre
              <input
                required
                value={customSubgenre}
                onChange={(event) => setCustomSubgenre(event.target.value)}
              />
            </label>
          )}
          {!isPresetDuration && (
            <label>
              Custom duration
              <input
                required
                value={project.expected_duration ?? ''}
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
              <select
                value={customAudience !== null ? 'custom' : project.target_audience || ''}
                onChange={(event) => {
                  if (event.target.value === 'custom') {
                    setCustomAudience('');
                    update('target_audience', '');
                  } else {
                    setCustomAudience(null);
                    update('target_audience', event.target.value);
                  }
                }}
              >
                <option value="">Select a target audience</option>
                {targetAudiences.map((audience) => (
                  <option key={audience} value={audience}>{audience}</option>
                ))}
                <option value="custom">Other / custom</option>
              </select>
            </label>
          </div>
          {customAudience !== null && (
            <label>
              Custom target audience
              <input
                required
                value={customAudience}
                onChange={(event) => setCustomAudience(event.target.value)}
              />
            </label>
          )}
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
          <p className="muted-copy ai-privacy-note">
            When you ask for options, your current story details are sent to the configured AI provider.
            Suggestions only enter this form when you choose them.
          </p>
          {([
            ['logline', 'Logline'],
            ['premise', 'Premise'],
            ['theme', 'Theme'],
            ['synopsis', 'Synopsis'],
          ] as const).map(([field, label]) => (
            <div className="story-ai-field" key={field}>
              <label htmlFor={`new-project-${field}`}>
                {label}
                <textarea
                  id={`new-project-${field}`}
                  value={project[field] ?? ''}
                  onChange={(event) => update(field, event.target.value)}
                />
              </label>
              <StoryFieldAssistant
                field={field}
                currentValue={project[field] ?? ''}
                context={storyContext}
                onApply={(value) => applyStoryOption(field, value)}
              />
            </div>
          ))}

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
