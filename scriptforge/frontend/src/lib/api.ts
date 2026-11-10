export type ProductionType =
  | 'feature-film'
  | 'television-series'
  | 'short-film'
  | 'documentary';

export type Project = {
  id: number;
  title: string;
  description: string | null;
  production_type: ProductionType;
  genre: string;
  subgenre: string | null;
  expected_duration: string | null;
  language: string;
  setting: string | null;
  historical_period: string | null;
  target_audience: string | null;
  status: string;
  logline: string | null;
  premise: string | null;
  theme: string | null;
  synopsis: string | null;
  created_at: string;
  updated_at: string;
};

export type ProjectInput = Omit<Project, 'id' | 'created_at' | 'updated_at'>;

export type Character = {
  id: number;
  project_id: number;
  name: string;
  age: string | null;
  role: string | null;
  background: string | null;
  goal: string | null;
  internal_need: string | null;
  fear: string | null;
  weakness: string | null;
  arc: string | null;
  created_at: string;
};

export type CharacterInput = Omit<Character, 'id' | 'project_id' | 'created_at'>;

const configuredApiUrl = process.env.NEXT_PUBLIC_API_URL ?? 'http://127.0.0.1:8000';
const apiBaseUrl = configuredApiUrl.replace(/\/+$/, '').endsWith('/api/v1')
  ? configuredApiUrl.replace(/\/+$/, '')
  : `${configuredApiUrl.replace(/\/+$/, '')}/api/v1`;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      ...init,
      headers: {
        ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
        ...init?.headers,
      },
    });
  } catch {
    throw new Error(`Could not connect to the ScriptForge API at ${apiBaseUrl}.`);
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

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export const api = {
  listProjects: () => request<Project[]>('/projects'),
  getProject: (id: number) => request<Project>(`/projects/${id}`),
  createProject: (project: ProjectInput) =>
    request<Project>('/projects', { method: 'POST', body: JSON.stringify(project) }),
  updateProject: (id: number, project: Partial<ProjectInput>) =>
    request<Project>(`/projects/${id}`, { method: 'PATCH', body: JSON.stringify(project) }),
  listCharacters: (projectId: number) =>
    request<Character[]>(`/projects/${projectId}/characters`),
  createCharacter: (projectId: number, character: CharacterInput) =>
    request<Character>(`/projects/${projectId}/characters`, {
      method: 'POST',
      body: JSON.stringify(character),
    }),
  updateCharacter: (projectId: number, characterId: number, character: Partial<CharacterInput>) =>
    request<Character>(`/projects/${projectId}/characters/${characterId}`, {
      method: 'PATCH',
      body: JSON.stringify(character),
    }),
  deleteCharacter: (projectId: number, characterId: number) =>
    request<void>(`/projects/${projectId}/characters/${characterId}`, { method: 'DELETE' }),
};
