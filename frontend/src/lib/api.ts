export type ProductionType =
  | 'feature-film'
  | 'television-series'
  | 'short-film'
  | 'documentary';

export type User = { id: number; name: string; email: string };

export type Project = {
  id: number;
  title: string;
  description: string | null;
  production_type: ProductionType;
  genres: string[];
  genre: string;
  subgenre: string | null;
  expected_duration: string | null;
  language: string;
  setting: string | null;
  historical_period: string | null;
  target_audience: string | null;
  production_scale: string | null;
  country: string | null;
  region: string | null;
  community: string | null;
  time_period: string | null;
  number_of_seasons: number | null;
  episodes_per_season: number | null;
  status: string;
  archived: boolean;
  progress: number;
  last_opened_at: string | null;
  logline: string | null;
  premise: string | null;
  theme: string | null;
  synopsis: string | null;
  screenplay_outline: string | null;
  screenplay_notes: string | null;
  production_overview: string | null;
  shot_list: string | null;
  storyboard_notes: string | null;
  created_at: string;
  updated_at: string;
};

export type ProjectInput = Partial<Omit<Project, 'id' | 'created_at' | 'updated_at'>> &
  Pick<Project, 'title' | 'production_type' | 'genres'>;

export type Character = {
  id: number;
  project_id: number;
  name: string;
  age: string | null;
  role: string | null;
  occupation: string | null;
  personality: string | null;
  social_position: string | null;
  background: string | null;
  goal: string | null;
  internal_need: string | null;
  fear: string | null;
  weakness: string | null;
  strengths: string | null;
  motivations: string | null;
  secrets: string | null;
  relationships: string | null;
  arc: string | null;
  conflict: string | null;
  character_function: string | null;
  created_at: string;
};

export type CharacterInput = Partial<Omit<Character, 'id' | 'project_id' | 'created_at'>> &
  Pick<Character, 'name'>;

export type CharacterLink = {
  id: number;
  project_id: number;
  source_character_id: number;
  target_character_id: number;
  relationship: string;
  created_at: string;
};

export type StorySections = Record<string, unknown> & {
  logline: string;
  premise: string;
  theme_question: string;
  deeper_meaning: string;
  audience_response: string;
  synopsis?: string;
  setting: Record<string, string>;
};

export type StoryDocument = {
  project_id: number;
  sections: StorySections;
  version: number;
  updated_at: string;
  approved_versions: Array<{
    id: number;
    version: number;
    snapshot: Record<string, unknown>;
    created_at: string;
  }>;
};

export type StoryContext = {
  title: string | null;
  production_type: ProductionType | null;
  genre: string | null;
  subgenre: string | null;
  setting: string | null;
  historical_period: string | null;
  target_audience: string | null;
  logline: string | null;
  premise: string | null;
  theme: string | null;
  synopsis: string | null;
  existing_characters: CharacterInput[];
};

export type StoryField = 'logline' | 'premise' | 'theme' | 'synopsis';
export type StoryOption = { text: string; why_it_fits: string };
export type CharacterOption = { character: CharacterInput; why_it_fits: string };
export type StoryFieldSuggestionInput = {
  field: StoryField;
  current_value: string;
  context: StoryContext;
};
export type AIStatus = { configured: boolean; missing_variable: string | null };
export type ScreenplayElementType =
  | 'scene_heading'
  | 'action'
  | 'character'
  | 'dialogue'
  | 'parenthetical'
  | 'transition'
  | 'shot'
  | 'centered_text'
  | 'page_break';
export type ScreenplayElement = { id: string; type: ScreenplayElementType; text: string };
export type ScreenplaySelectionTarget = {
  element_id: string;
  start: number;
  end: number;
  text: string;
};
export type ScreenplayTitlePage = {
  title?: string;
  credit?: string;
  author?: string;
  contact?: string;
  email?: string;
  phone?: string;
  address?: string;
  draft_date?: string;
  registration?: string;
};
export type Screenplay = {
  id: number;
  project_id: number;
  project_title: string;
  production_type: ProductionType;
  expected_duration: string | null;
  elements: ScreenplayElement[];
  title_page: ScreenplayTitlePage;
  settings: { include_title_page?: boolean; watermark?: string; show_contd?: boolean };
  updated_at: string;
};
export type ScreenplayVersion = {
  id: number;
  label: string;
  source: 'autosave' | 'manual' | 'import';
  author_id: number;
  created_at: string;
  elements: ScreenplayElement[];
  title_page: ScreenplayTitlePage;
  settings: Screenplay['settings'];
};
export type RewriteRecommendation = {
  id: string;
  scene_number: number | null;
  target_element_id: string | null;
  original_passage: string;
  category: string;
  issue: string;
  explanation: string;
  suggested_alternative: string;
  expected_improvement: string;
  severity: 'must-fix' | 'should-fix' | 'optional';
  recommendation_type: 'text' | 'structural';
  applyable: boolean;
  status: 'pending' | 'accepted' | 'dismissed' | 'fix-later';
  applied?: boolean;
};
export type RewriteReport = {
  id: number;
  pass_name: 'Structure' | 'Character' | 'Dialogue' | 'Polish';
  status: 'in-progress' | 'complete' | 'partial';
  summary: {
    strengths?: string[];
    main_concerns?: string[];
    priority_order?: string[];
    chunks_completed?: number;
    chunks_total?: number;
    partial_error?: string;
    rule_based?: boolean;
    rule_based_checks?: boolean;
    stats?: {
      scene_count?: number;
      word_count?: number;
      estimated_pages?: number;
      target_pages?: number | null;
    };
  };
  recommendations: RewriteRecommendation[];
  source_version_id: number;
  created_at: string;
};
export type RewriteTask = {
  id: number;
  report_id: number;
  recommendation_id: string;
  scene_number: number | null;
  description: string;
  status: string;
  created_at: string;
};
export type StructureBeat = {
  id: string;
  title: string;
  description: string;
  act: string;
  start_page?: number;
  end_page?: number;
};
export type StructureScene = {
  id: string;
  scene_number?: number;
  heading: string;
  location: string;
  time: string;
  characters: string[];
  what_happens: string;
  objective: string;
  conflict: string;
  emotional_development: string;
  information_revealed: string;
  story_change: string;
  connection_next: string;
  beat_id: string | null;
  status: 'idea' | 'outlined' | 'approved';
  screenplay_element_id?: string;
  act?: string;
};
export type StructureAlternative = {
  direction: string;
  tradeoff: string;
  beat_index?: number;
  beats?: StructureBeat[];
  text?: string;
};
export type StructureData = {
  project_id: number;
  production_type: ProductionType;
  project: { title: string; genre?: string; genres?: string[]; duration?: string | null; setting?: string | null; period?: string | null; production_scale?: string | null };
  bible_approved: boolean;
  bible_version: number | null;
  needs_review?: boolean;
  needs_review_documents?: string[];
  progress?: Record<string, string>;
  frameworks?: Array<{ id: string; name: string; description: string }>;
  framework?: string;
  beats?: StructureBeat[];
  beat_alternatives?: StructureAlternative[];
  beat_status?: string;
  treatment?: string;
  treatment_alternatives?: StructureAlternative[];
  treatment_status?: string;
  scenes?: StructureScene[];
  outline_status?: string;
  seasons?: Array<Record<string, unknown>>;
  episodes?: Array<Record<string, unknown>>;
  selected_episode_id?: string | null;
  documentary_items?: Array<Record<string, unknown>>;
  consistency_flags?: Array<Record<string, unknown>>;
  characters?: Array<{ id: number; name: string; role: string | null }>;
};
export type StructureVersion = {
  id: number;
  document_type: string;
  label: string;
  snapshot: Partial<StructureData>;
  created_at: string;
};
export type Suggestion = {
  id: number;
  mode: string;
  prompt: string;
  response: string;
  status: 'pending' | 'accepted' | 'edited' | 'dismissed';
  target_field: string | null;
  created_at: string;
};

const configuredApiUrl = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';
const trimmedApiUrl = configuredApiUrl.replace(/\/+$/, '');
export const apiBaseUrl = trimmedApiUrl.endsWith('/api/v1')
  ? trimmedApiUrl
  : `${trimmedApiUrl}/api/v1`;

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      ...init,
      credentials: 'include',
      headers: {
        ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
        ...init?.headers,
      },
    });
  } catch {
    throw new Error(`Could not connect to the ScriptIt API at ${apiBaseUrl}.`);
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    const message =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map((item: { msg?: string }) => item.msg).filter(Boolean).join(' ')
          : `Request failed (${response.status}).`;
    throw new Error(message);
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  me: () => request<User>('/auth/me'),
  register: (name: string, email: string, password: string) =>
    request<User>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ name, email, password }),
    }),
  login: (email: string, password: string) =>
    request<User>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  logout: () => request<void>('/auth/logout', { method: 'POST' }),
  updateProfile: (name: string) =>
    request<User>('/auth/me', { method: 'PATCH', body: JSON.stringify({ name }) }),
  requestPasswordReset: (email: string) =>
    request<{ message: string }>('/auth/password-reset/request', {
      method: 'POST',
      body: JSON.stringify({ email }),
    }),
  resetPassword: (token: string, password: string) =>
    request<{ message: string }>('/auth/password-reset/confirm', {
      method: 'POST',
      body: JSON.stringify({ token, password }),
    }),
  listProjects: (includeArchived = false) =>
    request<Project[]>(`/projects?include_archived=${includeArchived}`),
  getProject: (id: number) => request<Project>(`/projects/${id}`),
  createProject: (project: ProjectInput) =>
    request<Project>('/projects', { method: 'POST', body: JSON.stringify(project) }),
  updateProject: (id: number, project: Partial<ProjectInput>) =>
    request<Project>(`/projects/${id}`, { method: 'PATCH', body: JSON.stringify(project) }),
  duplicateProject: (id: number) =>
    request<Project>(`/projects/${id}/duplicate`, { method: 'POST' }),
  deleteProject: (id: number) => request<void>(`/projects/${id}`, { method: 'DELETE' }),
  getStory: (id: number) => request<StoryDocument>(`/projects/${id}/story`),
  updateStory: (id: number, sections: StorySections) =>
    request<StoryDocument>(`/projects/${id}/story`, {
      method: 'PATCH',
      body: JSON.stringify({ sections }),
    }),
  approveStory: (id: number) =>
    request<{ id: number; version: number; snapshot: Record<string, unknown>; created_at: string }>(
      `/projects/${id}/story/approve`,
      { method: 'POST' },
    ),
  storyVersions: (id: number) =>
    request<Array<{
      version: number;
      sections: StorySections;
      characters: Character[];
      character_links: Array<{ source_character_id: number; target_character_id: number; relationship: string }>;
      created_at: string;
    }>>(
      `/projects/${id}/story/versions`,
    ),
  listCharacters: (projectId: number) =>
    request<Character[]>(`/projects/${projectId}/characters`),
  createCharacter: (projectId: number, character: CharacterInput) =>
    request<Character>(`/projects/${projectId}/characters`, {
      method: 'POST',
      body: JSON.stringify(character),
    }),
  updateCharacter: (projectId: number, characterId: number, character: CharacterInput) =>
    request<Character>(`/projects/${projectId}/characters/${characterId}`, {
      method: 'PATCH',
      body: JSON.stringify(character),
    }),
  deleteCharacter: (projectId: number, characterId: number) =>
    request<void>(`/projects/${projectId}/characters/${characterId}`, { method: 'DELETE' }),
  listCharacterLinks: (projectId: number) =>
    request<CharacterLink[]>(`/projects/${projectId}/character-links`),
  createCharacterLink: (
    projectId: number,
    link: Omit<CharacterLink, 'id' | 'project_id' | 'created_at'>,
  ) =>
    request<CharacterLink>(`/projects/${projectId}/character-links`, {
      method: 'POST',
      body: JSON.stringify(link),
    }),
  deleteCharacterLink: (projectId: number, linkId: number) =>
    request<void>(`/projects/${projectId}/character-links/${linkId}`, { method: 'DELETE' }),
  aiStatus: () => request<AIStatus>('/ai/status'),
  getScreenplay: (projectId: number) => request<Screenplay>(`/projects/${projectId}/screenplay`),
  saveScreenplay: (
    projectId: number,
    screenplay: Pick<Screenplay, 'elements' | 'title_page' | 'settings'> & {
      source?: 'autosave' | 'manual' | 'import';
      label?: string;
      snapshot?: boolean;
    },
  ) =>
    request<{ updated_at: string; element_count: number }>(`/projects/${projectId}/screenplay`, {
      method: 'PUT',
      body: JSON.stringify(screenplay),
    }),
  previewScreenplayImport: (projectId: number, text: string) =>
    request<{
      elements: ScreenplayElement[];
      title_page: ScreenplayTitlePage;
      element_count: number;
    }>(
      `/projects/${projectId}/screenplay/import/preview`,
      { method: 'POST', body: JSON.stringify({ text }) },
    ),
  screenplayVersions: (projectId: number) =>
    request<ScreenplayVersion[]>(`/projects/${projectId}/screenplay/versions`),
  rewriteReports: (projectId: number) =>
    request<RewriteReport[]>(`/projects/${projectId}/rewrites/reports`),
  rewriteTasks: (projectId: number) =>
    request<RewriteTask[]>(`/projects/${projectId}/rewrites/tasks`),
  analyzeRewritePass: (projectId: number, pass_name: RewriteReport['pass_name']) =>
    request<RewriteReport>(`/projects/${projectId}/rewrites/analyze`, {
      method: 'POST',
      body: JSON.stringify({ pass_name }),
    }),
  updateRewriteRecommendation: (
    projectId: number,
    reportId: number,
    recommendationId: string,
    action: 'accepted' | 'dismissed' | 'fix-later',
  ) =>
    request<RewriteReport>(
      `/projects/${projectId}/rewrites/reports/${reportId}/recommendations/${recommendationId}`,
      { method: 'PATCH', body: JSON.stringify({ action }) },
    ),
  applyRewriteRecommendation: (
    projectId: number,
    reportId: number,
    recommendationId: string,
    suggested_alternative?: string,
  ) =>
    request<{ applied: boolean; snapshot_id: number; recommendation_id: string }>(
      `/projects/${projectId}/rewrites/reports/${reportId}/recommendations/${recommendationId}/apply`,
      {
        method: 'POST',
        body: JSON.stringify({ suggested_alternative }),
      },
    ),
  getStructure: (projectId: number) =>
    request<StructureData>(`/projects/${projectId}/structure`),
  updateStructure: (projectId: number, changes: Partial<StructureData>) =>
    request<StructureData>(`/projects/${projectId}/structure`, {
      method: 'PUT',
      body: JSON.stringify({ changes }),
    }),
  approveStructure: (projectId: number, document: 'beat-sheet' | 'treatment' | 'outline' | 'season' | 'episode', override_gate = false) =>
    request<{ version_id: number; document: string; created_at: string }>(`/projects/${projectId}/structure/approve`, {
      method: 'POST',
      body: JSON.stringify({ document, override_gate }),
    }),
  generateStructure: (projectId: number, kind: 'beats' | 'treatments' | 'scenes' | 'season' | 'documentary' | 'analysis' | 'recommendation', episode_id?: string) =>
    request<{ suggestion: true; kind: string; result: Record<string, unknown> }>(`/projects/${projectId}/structure/generate`, {
      method: 'POST',
      body: JSON.stringify({ kind, episode_id }),
    }),
  structureVersions: (projectId: number) =>
    request<StructureVersion[]>(`/projects/${projectId}/structure/versions`),
  restoreStructureVersion: (projectId: number, versionId: number) =>
    request<{ restored_version_id: number }>(`/projects/${projectId}/structure/versions/${versionId}/restore`, {
      method: 'POST',
    }),
  sendOutlineToScreenplay: (projectId: number, append: boolean) =>
    request<{ element_count: number; scene_count: number; screenplay_id: number }>(`/projects/${projectId}/structure/send-to-screenplay`, {
      method: 'POST',
      body: JSON.stringify({ append }),
    }),
  restoreScreenplayVersion: (projectId: number, versionId: number) =>
    request<{ restored_version_id: number }>(
      `/projects/${projectId}/screenplay/versions/${versionId}/restore`,
      { method: 'POST' },
    ),
  downloadFountain: async (projectId: number) => {
    const response = await fetch(`${apiBaseUrl}/projects/${projectId}/screenplay/export/fountain`, {
      credentials: 'include',
    });
    if (!response.ok) throw new Error('Could not export the Fountain file.');
    return response.blob();
  },
  addProjectNote: (projectId: number, note: string) =>
    request<{ id: number; note: string; created_at: string }>(`/projects/${projectId}/notes`, {
      method: 'POST',
      body: JSON.stringify({ note }),
    }),
  listProjectNotes: (projectId: number) =>
    request<Array<{ id: number; note: string; created_at: string }>>(
      `/projects/${projectId}/notes`,
    ),
  chat: (projectId: number, message: string, mode: string, targetField: string | null) =>
    fetch(`${apiBaseUrl}/projects/${projectId}/ai/chat`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, mode, target_field: targetField }),
    }),
  updateSuggestion: (
    projectId: number,
    suggestionId: number,
    action: 'accepted' | 'edited' | 'dismissed',
    text?: string,
    targetField?: string | null,
  ) =>
    request<{
      id: number;
      status: string;
      target_field: string | null;
      story: { sections: StorySections; version: number } | null;
    }>(
      `/projects/${projectId}/ai/suggestions/${suggestionId}`,
      {
        method: 'PATCH',
        body: JSON.stringify({ action, text, target_field: targetField }),
      },
    ),
  listSuggestions: (projectId: number) =>
    request<Suggestion[]>(`/projects/${projectId}/ai/suggestions`),
  // Kept for older unmounted editor modules in the repository.
  listProductionChecklist: (projectId: number) =>
    request<never[]>(`/projects/${projectId}/production-checklist`),
  createProductionChecklistItem: (projectId: number, task: string) =>
    request<never>(`/projects/${projectId}/production-checklist`, {
      method: 'POST',
      body: JSON.stringify({ task }),
    }),
  updateProductionChecklistItem: (projectId: number, itemId: number, update: object) =>
    request<never>(`/projects/${projectId}/production-checklist/${itemId}`, {
      method: 'PATCH',
      body: JSON.stringify(update),
    }),
  deleteProductionChecklistItem: (projectId: number, itemId: number) =>
    request<void>(`/projects/${projectId}/production-checklist/${itemId}`, { method: 'DELETE' }),
  listScenes: (projectId: number) => request<never[]>(`/projects/${projectId}/scenes`),
  createScene: (projectId: number, scene: object) =>
    request<never>(`/projects/${projectId}/scenes`, {
      method: 'POST',
      body: JSON.stringify(scene),
    }),
  updateScene: (projectId: number, sceneId: number, scene: object) =>
    request<never>(`/projects/${projectId}/scenes/${sceneId}`, {
      method: 'PATCH',
      body: JSON.stringify(scene),
    }),
  reorderScenes: (projectId: number, sceneIds: number[]) =>
    request<never[]>(`/projects/${projectId}/scenes/order`, {
      method: 'PATCH',
      body: JSON.stringify({ scene_ids: sceneIds }),
    }),
  deleteScene: (projectId: number, sceneId: number) =>
    request<void>(`/projects/${projectId}/scenes/${sceneId}`, { method: 'DELETE' }),
  suggestStoryField: (input: StoryFieldSuggestionInput) =>
    request<{ options: StoryOption[] }>('/ai/story-field-options', {
      method: 'POST',
      body: JSON.stringify(input),
    }),
  suggestCharacterProfiles: (current_character: CharacterInput, context: StoryContext) =>
    request<{ options: CharacterOption[] }>('/ai/character-options', {
      method: 'POST',
      body: JSON.stringify({ current_character, context }),
    }),
};
