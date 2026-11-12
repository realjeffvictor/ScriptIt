'use client';

import Link from 'next/link';
import { ChangeEvent, CSSProperties, KeyboardEvent, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';

import {
  api,
  Screenplay,
  ScreenplayElement,
  ScreenplayElementType,
  ScreenplaySelectionTarget,
  ScreenplayVersion,
  StoryDocument,
} from '@/lib/api';

import styles from './screenplay.module.css';

const typeNames: Record<ScreenplayElementType, string> = {
  scene_heading: 'Scene Heading',
  action: 'Action',
  character: 'Character',
  dialogue: 'Dialogue',
  parenthetical: 'Parenthetical',
  transition: 'Transition',
  shot: 'Shot',
  centered_text: 'Centered Text',
  page_break: 'Page Break',
};
const shortcuts: ScreenplayElementType[] = [
  'scene_heading', 'action', 'character', 'parenthetical', 'dialogue', 'transition',
];
const times = ['DAY', 'NIGHT', 'DAWN', 'DUSK', 'MORNING', 'EVENING', 'CONTINUOUS', 'LATER'];
const transitions = ['CUT TO:', 'FADE IN:', 'FADE OUT.', 'DISSOLVE TO:', 'SMASH CUT TO:'];
const PAGE_LINES = 54;

type Props = { params: { projectId: string } };
type ViewMode = 'edit' | 'preview';
type EditorSnapshot = Pick<Screenplay, 'elements' | 'title_page' | 'settings'>;
type LocalDraft = EditorSnapshot & { saved_at: number };

function localDraftKey(projectId: number) {
  return `scriptforge:screenplay:${projectId}`;
}

function readLocalDraft(projectId: number): LocalDraft | null {
  try {
    const stored = window.localStorage.getItem(localDraftKey(projectId));
    if (!stored) return null;
    const parsed: unknown = JSON.parse(stored);
    if (!parsed || typeof parsed !== 'object') return null;
    const value = parsed as Record<string, unknown>;
    const isElement = (element: unknown): element is ScreenplayElement => {
      if (!element || typeof element !== 'object') return false;
      const item = element as Record<string, unknown>;
      return typeof item.id === 'string'
        && typeof item.text === 'string'
        && typeof item.type === 'string'
        && ['scene_heading', 'action', 'character', 'dialogue', 'parenthetical', 'transition', 'shot', 'centered_text', 'page_break'].includes(item.type);
    };
    const titlePage = value.title_page;
    const settings = value.settings;
    if (!Array.isArray(value.elements) || !value.elements.every(isElement)
      || !titlePage || typeof titlePage !== 'object' || Array.isArray(titlePage)
      || !Object.values(titlePage).every((item) => typeof item === 'string')
      || !settings || typeof settings !== 'object' || Array.isArray(settings)
      || !Object.values(settings).every((item) => typeof item === 'boolean' || typeof item === 'string')
      || typeof value.saved_at !== 'number') {
      return null;
    }
    return {
      elements: value.elements,
      title_page: titlePage as Screenplay['title_page'],
      settings: settings as Screenplay['settings'],
      saved_at: value.saved_at,
    };
  } catch {
    return null;
  }
}

function writeLocalDraft(projectId: number, draft: EditorSnapshot, onError: (message: string) => void) {
  try {
    window.localStorage.setItem(localDraftKey(projectId), JSON.stringify({ ...draft, saved_at: Date.now() }));
  } catch {
    onError('A local recovery copy could not be saved. Check available browser storage.');
  }
}

function makeElement(type: ScreenplayElementType, text = ''): ScreenplayElement {
  return { id: crypto.randomUUID(), type, text };
}

function normalizedText(type: ScreenplayElementType, text: string) {
  if (type === 'scene_heading' || type === 'character' || type === 'transition') return text.toUpperCase();
  if (type === 'parenthetical') {
    const inner = text.replace(/^\s*\(|\)\s*$/g, '').toLowerCase();
    return inner ? `(${inner})` : '';
  }
  return text;
}

function wordsIn(elements: ScreenplayElement[]) {
  return elements.reduce((sum, item) => sum + (item.text.match(/\b[\w'-]+\b/g)?.length ?? 0), 0);
}

function estimateElementLines(element: ScreenplayElement) {
  const width = element.type === 'dialogue' ? 35
    : element.type === 'parenthetical' ? 30
      : element.type === 'character' ? 30
        : 60;
  const lines = element.text.split('\n').reduce((total, row) => total + Math.max(1, Math.ceil(row.length / width)), 0);
  return element.type === 'page_break' ? 55 : lines + 1;
}

function wrapWords(text: string, width: number) {
  const rows: string[] = [];
  for (const paragraph of text.split('\n')) {
    let line = '';
    for (const word of paragraph.split(/\s+/).filter(Boolean)) {
      if (line && `${line} ${word}`.length > width) {
        rows.push(line);
        line = word;
      } else {
        line = line ? `${line} ${word}` : word;
      }
    }
    rows.push(line);
  }
  return rows;
}

function paginate(elements: ScreenplayElement[], showContd: boolean) {
  const pages: ScreenplayElement[][] = [[]];
  let used = 0;
  for (let index = 0; index < elements.length; index += 1) {
    const element = elements[index];
    if (element.type === 'page_break') {
      if (pages[pages.length - 1].length) pages.push([]);
      used = 0;
      continue;
    }
    if (element.type === 'dialogue') {
      let remainingLines = wrapWords(element.text, 35);
      if (remainingLines.length + 1 <= PAGE_LINES - used) {
        pages[pages.length - 1].push(element);
        used += estimateElementLines(element);
        continue;
      }
      const previousSpeaker = [...elements.slice(0, index)].reverse().find((item) => item.type === 'character');
      while (remainingLines.length) {
        const markerLines = showContd ? 1 : 0;
        let capacity = PAGE_LINES - used - markerLines - 1;
        if (capacity < 1) {
          pages.push([]);
          used = 0;
          if (previousSpeaker) {
            const speakerName = previousSpeaker.text.replace(/\s*\(CONT'D\)$/i, '');
            const continuedSpeaker = {
              ...previousSpeaker,
              id: `${previousSpeaker.id}-continued-${index}-${pages.length}`,
              text: `${speakerName}${showContd ? " (CONT'D)" : ''}`,
            };
            pages[pages.length - 1].push(continuedSpeaker);
            used = estimateElementLines(continuedSpeaker);
          }
          capacity = PAGE_LINES - used - markerLines - 1;
        }
        const willSplit = remainingLines.length + 1 > PAGE_LINES - used;
        const part = remainingLines.splice(0, willSplit ? Math.max(1, capacity) : remainingLines.length);
        const continues = remainingLines.length > 0;
        const text = `${part.join('\n')}${continues && showContd ? '\n(MORE)' : ''}`;
        pages[pages.length - 1].push({ ...element, text });
        used += part.length + (continues && showContd ? 2 : 1);
        if (continues) {
          pages.push([]);
          used = 0;
          if (previousSpeaker) {
            const speakerName = previousSpeaker.text.replace(/\s*\(CONT'D\)$/i, '');
            const continuedSpeaker = {
              ...previousSpeaker,
              id: `${previousSpeaker.id}-continued-${index}-${pages.length}`,
              text: `${speakerName}${showContd ? " (CONT'D)" : ''}`,
            };
            pages[pages.length - 1].push(continuedSpeaker);
            used = estimateElementLines(continuedSpeaker);
          }
        }
      }
      continue;
    }
    const lines = estimateElementLines(element);
    const next = elements[index + 1];
    const keepWithNext = element.type === 'scene_heading' || element.type === 'character';
    const required = lines + (keepWithNext && next ? (element.type === 'character' ? 3 : 2) : 0);
    if (used && used + required > PAGE_LINES) {
      pages.push([]);
      used = 0;
    }
    pages[pages.length - 1].push(element);
    used += lines;
  }
  if (pages.length > 1 && pages[pages.length - 1].length === 0) pages.pop();
  return pages;
}

function download(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = name;
  anchor.click();
  URL.revokeObjectURL(url);
}

export default function ScreenplayEditorPage({ params }: Props) {
  const projectId = Number(params.projectId);
  const [script, setScript] = useState<Screenplay | null>(null);
  const [view, setView] = useState<ViewMode>('edit');
  const [theme, setTheme] = useState<'warm' | 'dark'>('warm');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [split, setSplit] = useState(false);
  const [story, setStory] = useState<StoryDocument | null>(null);
  const [collapsed, setCollapsed] = useState(false);
  const [focused, setFocused] = useState(false);
  const [versions, setVersions] = useState<ScreenplayVersion[]>([]);
  const [versionLabel, setVersionLabel] = useState('');
  const [compareVersion, setCompareVersion] = useState<ScreenplayVersion | null>(null);
  const [findText, setFindText] = useState('');
  const [replaceText, setReplaceText] = useState('');
  const [caseSensitive, setCaseSensitive] = useState(false);
  const [importText, setImportText] = useState('');
  const [importPreview, setImportPreview] = useState<ScreenplayElement[] | null>(null);
  const [importTitlePage, setImportTitlePage] = useState<Screenplay['title_page'] | null>(null);
  const [selectedText, setSelectedText] = useState('');
  const [selectionTarget, setSelectionTarget] = useState<ScreenplaySelectionTarget | null>(null);
  const [draggedScene, setDraggedScene] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState('Loading screenplay…');
  const [activeElementId, setActiveElementId] = useState<string | null>(null);
  const [pageZoom, setPageZoom] = useState(1);
  const editorColumnRef = useRef<HTMLElement>(null);
  const textareas = useRef(new Map<string, HTMLTextAreaElement>());
  const pendingFocus = useRef<{ id: string; atEnd: boolean } | null>(null);
  const undoStack = useRef<EditorSnapshot[]>([]);
  const redoStack = useRef<EditorSnapshot[]>([]);
  const continuationCandidates = useRef(new Set<string>());
  const scriptRef = useRef<Screenplay | null>(null);
  const lastSnapshot = useRef('');
  const lastEditAt = useRef(0);
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const activeTimer = useRef<ReturnType<typeof setInterval> | null>(null);

  const updateScript = useCallback((mutate: (current: Screenplay) => Screenplay) => {
    lastEditAt.current = Date.now();
    const current = scriptRef.current;
    if (!current) return;
    undoStack.current.push({ elements: current.elements, title_page: current.title_page, settings: current.settings });
    if (undoStack.current.length > 500) undoStack.current.shift();
    redoStack.current = [];
    const next = mutate(current);
    writeLocalDraft(projectId, next, setError);
    scriptRef.current = next;
    setScript(next);
  }, [projectId]);

  useEffect(() => {
    function acceptScreenplaySuggestion(event: Event) {
      const { target, text } = (event as CustomEvent<{
        target: ScreenplaySelectionTarget;
        text: string;
      }>).detail;
      const current = scriptRef.current;
      const element = current?.elements.find((item) => item.id === target.element_id);
      if (!current || !element || element.text.slice(target.start, target.end) !== target.text) {
        setError('The selected text changed while the suggestion was being prepared. Select it again before applying.');
        return;
      }
      updateScript((latest) => ({
        ...latest,
        elements: latest.elements.map((item) => item.id === target.element_id
          ? {
            ...item,
            text: normalizedText(
              item.type,
              `${item.text.slice(0, target.start)}${text}${item.text.slice(target.end)}`,
            ),
          }
          : item),
      }));
      setSelectedText('');
      setSelectionTarget(null);
      focusElement(target.element_id);
    }
    window.addEventListener('scriptforge:screenplay-suggestion-accepted', acceptScreenplaySuggestion);
    return () => window.removeEventListener('scriptforge:screenplay-suggestion-accepted', acceptScreenplaySuggestion);
  }, [updateScript]);

  scriptRef.current = script;
  useLayoutEffect(() => {
    const request = pendingFocus.current;
    if (!request) return;
    const target = textareas.current.get(request.id);
    if (!target) return;
    target.focus();
    if (request.atEnd) target.setSelectionRange(target.value.length, target.value.length);
    pendingFocus.current = null;
  }, [script]);

  const persist = useCallback(async (
    source: 'autosave' | 'manual' | 'import' = 'autosave',
    label?: string,
    snapshot = false,
  ) => {
    const current = scriptRef.current;
    if (!current) return;
    setSaving(true);
    try {
      await api.saveScreenplay(projectId, {
        elements: current.elements,
        title_page: current.title_page,
        settings: current.settings,
        source,
        label,
        snapshot,
      });
      const savedSnapshot = JSON.stringify([current.elements, current.title_page, current.settings]);
      lastSnapshot.current = savedSnapshot;
      const draft = readLocalDraft(projectId);
      if (draft && JSON.stringify([draft.elements, draft.title_page, draft.settings]) === savedSnapshot) {
        window.localStorage.removeItem(localDraftKey(projectId));
      }
      if (JSON.stringify([
        scriptRef.current?.elements,
        scriptRef.current?.title_page,
        scriptRef.current?.settings,
      ]) === savedSnapshot) {
        setAnnouncement('Saved');
      }
      if (source !== 'autosave' || snapshot) setVersions(await api.screenplayVersions(projectId));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not save screenplay.');
      setAnnouncement('Save failed');
    } finally {
      setSaving(false);
    }
  }, [projectId]);

  useEffect(() => {
    let active = true;
    Promise.all([api.getScreenplay(projectId), api.getStory(projectId), api.screenplayVersions(projectId)])
      .then(([loaded, storyDocument, screenplayVersions]) => {
        if (!active) return;
        const draft = readLocalDraft(projectId);
        const recoveredDraft = draft && draft.saved_at > Date.parse(loaded.updated_at);
        const next = { ...loaded };
        if (recoveredDraft) {
          next.elements = draft.elements;
          next.title_page = draft.title_page;
          next.settings = draft.settings;
          setAnnouncement('Recovered unsaved changes · saving…');
        } else {
          if (draft) window.localStorage.removeItem(localDraftKey(projectId));
          if (!next.elements.length) next.elements = [makeElement('scene_heading'), makeElement('action')];
          setAnnouncement('Saved');
        }
        setScript(next);
        setStory(storyDocument);
        setVersions(screenplayVersions);
        lastSnapshot.current = JSON.stringify([loaded.elements, loaded.title_page, loaded.settings]);
      })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : 'Could not load screenplay.'));
    return () => { active = false; };
  }, [projectId]);

  useEffect(() => {
    if (!script) return;
    if (saveTimer.current) clearTimeout(saveTimer.current);
    const snapshot = JSON.stringify([script.elements, script.title_page, script.settings]);
    if (snapshot === lastSnapshot.current) return;
    setAnnouncement('Saving…');
    saveTimer.current = setTimeout(() => { void persist(); }, 1800);
    return () => { if (saveTimer.current) clearTimeout(saveTimer.current); };
  }, [script, persist]);

  useEffect(() => {
    activeTimer.current = setInterval(() => {
      if (scriptRef.current && Date.now() - lastEditAt.current < 10 * 60 * 1000) {
        void persist('autosave', `Automatic snapshot · ${new Date().toLocaleString()}`, true);
      }
    }, 10 * 60 * 1000);
    return () => { if (activeTimer.current) clearInterval(activeTimer.current); };
  }, [persist]);

  useEffect(() => {
    function onKeyDown(event: globalThis.KeyboardEvent) {
      if (event.key === 'Escape') setFocused(false);
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'z') {
        event.preventDefault();
        if (event.shiftKey) redo();
        else undo();
      } else if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'y') {
        event.preventDefault();
        redo();
      }
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  });

  useEffect(() => {
    window.dispatchEvent(new CustomEvent('scriptforge:focus-mode', { detail: { active: focused } }));
    return () => {
      if (focused) window.dispatchEvent(new CustomEvent('scriptforge:focus-mode', { detail: { active: false } }));
    };
  }, [focused]);

  useEffect(() => {
    const column = editorColumnRef.current;
    if (!column || typeof ResizeObserver === 'undefined') return;
    const updateZoom = () => setPageZoom(Math.min(1, Math.max(0.4, column.clientWidth / 816)));
    const observer = new ResizeObserver(updateZoom);
    observer.observe(column);
    updateZoom();
    return () => observer.disconnect();
  }, []);

  function undo() {
    const current = scriptRef.current;
    if (!current || !undoStack.current.length) return;
    redoStack.current.push({ elements: current.elements, title_page: current.title_page, settings: current.settings });
    const prior = undoStack.current.pop()!;
    const next = { ...current, ...prior };
    writeLocalDraft(projectId, next, setError);
    scriptRef.current = next;
    setScript(next);
  }
  function redo() {
    const current = scriptRef.current;
    if (!current || !redoStack.current.length) return;
    undoStack.current.push({ elements: current.elements, title_page: current.title_page, settings: current.settings });
    const next = redoStack.current.pop()!;
    const restored = { ...current, ...next };
    writeLocalDraft(projectId, restored, setError);
    scriptRef.current = restored;
    setScript(restored);
  }
  function focusElement(id: string, atEnd = false) {
    const target = textareas.current.get(id);
    if (!target) {
      pendingFocus.current = { id, atEnd };
      return;
    }
    target.focus();
    if (atEnd) target.setSelectionRange(target.value.length, target.value.length);
    pendingFocus.current = null;
  }
  function changeElement(id: string, value: string) {
    if (!script) return;
    const item = script.elements.find((element) => element.id === id);
    if (!item) return;
    let normalized = normalizedText(item.type, value);
    if (item.type === 'character' && normalized.trim()) {
      const currentIndex = script.elements.findIndex((element) => element.id === id);
      let lastDialogue = -1;
      for (let index = 0; index < currentIndex; index += 1) {
        if (script.elements[index].type === 'dialogue') lastDialogue = index;
      }
      const speaker = lastDialogue >= 0
        ? [...script.elements.slice(0, lastDialogue)].reverse().find((element) => element.type === 'character')
        : undefined;
      const afterSpeech = script.elements.slice(lastDialogue + 1, currentIndex);
      const onlyActionSinceSpeech = lastDialogue >= 0 && (
        continuationCandidates.current.has(id)
        || (afterSpeech.some((element) => element.type === 'action')
          && afterSpeech.every((element) => element.type === 'action'))
      );
      const name = normalized.replace(/\s*\(CONT'D\)$/i, '');
      const previousName = speaker?.text.replace(/\s*\(CONT'D\)$/i, '');
      if (previousName && onlyActionSinceSpeech && previousName === name) {
        normalized = `${name} (CONT'D)`;
        continuationCandidates.current.delete(id);
      } else if (previousName && continuationCandidates.current.has(id) && name && !previousName.startsWith(name)) {
        continuationCandidates.current.delete(id);
      }
    }
    updateScript((current) => ({
      ...current,
      elements: current.elements.map((element) => element.id === id ? { ...element, text: normalized } : element),
    }));
  }
  function insertAfter(index: number, type: ScreenplayElementType, text = '') {
    if (!script) return;
    const element = makeElement(type, text);
    updateScript((current) => ({
      ...current,
      elements: [...current.elements.slice(0, index + 1), element, ...current.elements.slice(index + 1)],
    }));
    focusElement(element.id);
  }
  function onEditorKey(event: KeyboardEvent<HTMLTextAreaElement>, index: number, element: ScreenplayElement) {
    if (!script) return;
    const currentText = event.currentTarget.value;
    const blank = !currentText.trim();
    const targetType = (type: ScreenplayElementType) => {
      event.preventDefault();
      const following = script.elements[index + 1];
      if (event.key === 'Enter' && following?.type === type && !following.text.trim()) {
        focusElement(following.id);
        return;
      }
      if (event.key === 'Backspace' && blank && index > 0) {
        updateScript((current) => ({ ...current, elements: current.elements.filter((item) => item.id !== element.id) }));
        focusElement(script.elements[index - 1].id, true);
      } else if (event.key === 'Enter' && element.type === 'action' && blank) {
        if (!script) return;
        const updated = { ...element, type: 'scene_heading' as const, text: currentText || 'INT. ' };
        updateScript((current) => ({
          ...current,
          elements: current.elements.map((item) => item.id === element.id ? updated : item),
        }));
      } else {
        insertAfter(index, type);
      }
    };
    if ((event.metaKey || event.ctrlKey) && /^[1-6]$/.test(event.key)) {
      event.preventDefault();
      const type = shortcuts[Number(event.key) - 1];
      updateScript((current) => ({
        ...current,
        elements: current.elements.map((item) => item.id === element.id
          ? { ...item, type, text: normalizedText(type, currentText) }
          : item),
      }));
      return;
    }
    if (event.key === 'Tab') {
      event.preventDefault();
      if (element.type === 'dialogue') {
        insertAfter(index, 'parenthetical', '()');
        return;
      }
      if (element.type === 'action' && blank) {
        let lastDialogue = -1;
        script.elements.forEach((item, elementIndex) => {
          if (elementIndex < index && item.type === 'dialogue') lastDialogue = elementIndex;
        });
        const afterSpeech = lastDialogue >= 0 ? script.elements.slice(lastDialogue + 1, index + 1) : [];
        if (afterSpeech.length > 0 && afterSpeech.every((item) => item.type === 'action')) {
          continuationCandidates.current.add(element.id);
        }
        updateScript((current) => ({
          ...current,
          elements: current.elements.map((item) => item.id === element.id
            ? { ...item, type: 'character' }
            : item),
        }));
        return;
      }
      const next = shortcuts[(shortcuts.indexOf(element.type) + 1) % shortcuts.length];
      if (!blank) insertAfter(index, next);
      else updateScript((current) => ({
        ...current,
        elements: current.elements.map((item) => item.id === element.id ? { ...item, type: next } : item),
      }));
      return;
    }
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      if (element.type === 'scene_heading') targetType('action');
      else if (element.type === 'character') targetType('dialogue');
      else if (element.type === 'parenthetical') targetType('dialogue');
      else if (element.type === 'dialogue' || element.type === 'action') targetType('action');
      else targetType('action');
      return;
    }
    if (event.key === 'Backspace' && !currentText && index > 0) {
      event.preventDefault();
      updateScript((current) => ({ ...current, elements: current.elements.filter((item) => item.id !== element.id) }));
      focusElement(script?.elements[index - 1].id ?? '', true);
      return;
    }
    if (element.type === 'action' && event.key === ' ' && /^(int|ext)\.$/i.test(currentText.trim())) {
      event.preventDefault();
      updateScript((current) => ({
        ...current,
        elements: current.elements.map((item) => item.id === element.id
          ? { ...item, type: 'scene_heading', text: `${currentText.toUpperCase()} ` }
          : item),
      }));
    }
  }
  function updateTitle(key: keyof Screenplay['title_page'], value: string) {
    updateScript((current) => ({
      ...current,
      title_page: { ...current.title_page, [key]: value },
    }));
  }
  function updateIncludeTitlePage(include: boolean) {
    updateScript((current) => ({
      ...current,
      settings: { ...current.settings, include_title_page: include },
    }));
  }
  function updateSetting(key: keyof Screenplay['settings'], value: boolean | string) {
    updateScript((current) => ({
      ...current,
      settings: { ...current.settings, [key]: value },
    }));
  }
  async function loadVersions() {
    setVersions(await api.screenplayVersions(projectId));
  }
  async function restoreVersion(version: ScreenplayVersion) {
    if (!script || !window.confirm(`Restore "${version.label}"? The current screenplay will be preserved as a new version.`)) return;
    try {
      await api.restoreScreenplayVersion(projectId, version.id);
      const restored = await api.getScreenplay(projectId);
      window.localStorage.removeItem(localDraftKey(projectId));
      scriptRef.current = restored;
      setScript(restored);
      lastSnapshot.current = JSON.stringify([restored.elements, restored.title_page, restored.settings]);
      setCompareVersion(null);
      await loadVersions();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not restore screenplay version.');
    }
  }
  async function previewImport() {
    try {
      const result = await api.previewScreenplayImport(projectId, importText);
      setImportPreview(result.elements);
      setImportTitlePage(result.title_page);
      setError('');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not parse screenplay text.');
    }
  }
  async function onImportFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setImportText(await file.text());
    setImportPreview(null);
    setImportTitlePage(null);
  }
  async function commitImport() {
    if (!script || !importPreview) return;
    const next = {
      ...script,
      elements: importPreview,
      title_page: { ...script.title_page, ...importTitlePage },
    };
    try {
      await api.saveScreenplay(projectId, {
        elements: next.elements,
        title_page: next.title_page,
        settings: next.settings,
        source: 'import',
        label: 'Imported screenplay',
      });
      window.localStorage.removeItem(localDraftKey(projectId));
      scriptRef.current = next;
      setScript(next);
      lastSnapshot.current = JSON.stringify([next.elements, next.title_page, next.settings]);
      setImportPreview(null);
      setImportTitlePage(null);
      setImportText('');
      await loadVersions();
      setAnnouncement('Saved');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not import screenplay.');
    }
  }
  async function exportFountain() {
    try {
      download(await api.downloadFountain(projectId), `${script?.project_title ?? 'screenplay'}.fountain`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not export Fountain.');
    }
  }
  async function exportPdf() {
    try {
      const loadedFaces = await document.fonts.load('12pt "Courier Prime"');
      if (!loadedFaces.length) throw new Error('Courier Prime could not be loaded for PDF export.');
      await document.fonts.ready;
      window.print();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not prepare PDF export.');
    }
  }
  function replaceAll(all: boolean) {
    if (!script || !findText) return;
    const pattern = findText.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const matcher = new RegExp(pattern, `${caseSensitive ? '' : 'i'}${all ? 'g' : ''}`);
    if (!script.elements.some((element) => new RegExp(pattern, caseSensitive ? '' : 'i').test(element.text))) return;
    let replaced = false;
    updateScript((current) => ({
      ...current,
      elements: current.elements.map((element) => {
        if (replaced && !all) return element;
        matcher.lastIndex = 0;
        if (!matcher.test(element.text)) return element;
        replaced = true;
        matcher.lastIndex = 0;
        return {
          ...element,
          text: normalizedText(element.type, element.text.replace(matcher, () => replaceText)),
        };
      }),
    }));
  }
  function reorderScene(source: string, destination: string) {
    if (!script || source === destination) return;
    const start = script.elements.findIndex((element) => element.id === source);
    const end = script.elements.findIndex((element) => element.id === destination);
    if (start < 0 || end < 0) return;
    const nextHeading = script.elements.findIndex((element, index) => index > start && element.type === 'scene_heading');
    const sceneEnd = nextHeading < 0 ? script.elements.length : nextHeading;
    const scene = script.elements.slice(start, sceneEnd);
    const without = [...script.elements.slice(0, start), ...script.elements.slice(sceneEnd)];
    let insertion = without.findIndex((element) => element.id === destination);
    if (insertion < 0) insertion = without.length;
    else if (start < end) {
      const destSceneStart = without.findIndex((element) => element.id === destination);
      insertion = destSceneStart;
    }
    without.splice(insertion, 0, ...scene);
    updateScript((current) => ({ ...current, elements: without }));
  }
  function requestSelected(action: string) {
    if (!selectedText) return;
    const target = selectionTarget?.text === selectedText ? selectionTarget : null;
    const selectedIndex = target
      ? script?.elements.findIndex((element) => element.id === target.element_id) ?? -1
      : -1;
    let sceneContext = '';
    if (script && selectedIndex >= 0) {
      const headings = script.elements
        .map((element, index) => element.type === 'scene_heading' ? index : -1)
        .filter((index) => index >= 0);
      const currentScene = headings.findIndex((index) => index <= selectedIndex);
      const firstScene = currentScene >= 0 ? headings[Math.max(0, currentScene - 1)] : 0;
      const afterScene = currentScene >= 0 ? headings[currentScene + 2] : headings[0];
      const lastScene = afterScene ?? script.elements.length;
      sceneContext = script.elements
        .slice(firstScene, lastScene)
        .map((element) => `${typeNames[element.type]}: ${element.text}`)
        .join('\n')
        .slice(0, 3500);
    }
    if (selectedText.length > 3000) {
      setError('Select 3,000 characters or fewer for selected-text assistance.');
      return;
    }
    window.dispatchEvent(new CustomEvent('scriptforge:assistant-prompt', {
      detail: {
        message: `${action} for the selected screenplay text. Return at most three concise alternatives, each starting with "Alternative 1:", "Alternative 2:", or "Alternative 3:". Return only alternatives, without commentary. Keep continuity with the approved Story Bible and surrounding script. Never change the screenplay automatically.\n\nSelected text:\n${selectedText}\n\nSurrounding screenplay scenes:\n${sceneContext || '(not available)'}`,
        screenplayTarget: target ?? undefined,
      },
    }));
  }
  function suggestionsFor(element: ScreenplayElement) {
    if (element.type === 'scene_heading') {
      const locationPrefix = /^(INT\.\/EXT\.|INT\.|EXT\.)\s*/i;
      const prefix = locationPrefix.exec(element.text)?.[1] ?? 'INT.';
      const locations = Array.from(new Set(scenes.map((scene) => scene.text
        .replace(locationPrefix, '')
        .split(' - ')[0]
        .trim()).filter(Boolean)));
      const location = element.text.replace(locationPrefix, '').split(' - ')[0].trim();
      const prefixSuggestions = ['INT. ', 'EXT. ', 'INT./EXT. '];
      const locationSuggestions = locations.map((item) => `${prefix} ${item}`);
      const timeSuggestions = location
        ? times.map((time) => `${prefix} ${location} - ${time}`)
        : times.map((time) => `${prefix} - ${time}`);
      return Array.from(new Set([...prefixSuggestions, ...locationSuggestions, ...timeSuggestions]));
    }
    if (element.type === 'character') {
      const bibleNames = (story?.approved_versions ?? []).flatMap((version) => {
        const snapshot = version.snapshot as { characters?: Array<{ name?: string }> };
        return snapshot.characters?.map((character) => character.name ?? '') ?? [];
      });
      return Array.from(new Set([...characters.map(([name]) => name), ...bibleNames])).filter(Boolean);
    }
    if (element.type === 'transition') return transitions;
    return [];
  }

  const pages = useMemo(
    () => paginate(script?.elements ?? [], script?.settings.show_contd !== false),
    [script?.elements, script?.settings.show_contd],
  );
  const scenes = useMemo(() => script?.elements.filter((element) => element.type === 'scene_heading') ?? [], [script?.elements]);
  const characters = useMemo(() => {
    const lines = new Map<string, number>();
    for (const element of script?.elements ?? []) {
      if (element.type === 'character') {
        const key = element.text.replace(/\s*\(CONT'D\)$/i, '');
        lines.set(key, (lines.get(key) ?? 0) + 1);
      }
    }
    return Array.from(lines.entries());
  }, [script?.elements]);

  if (!script) return <main className={styles.loading}>{error || 'Loading screenplay…'}</main>;
  const targetMatch = script.expected_duration?.match(/(\d+)\s*[-–]\s*(\d+)/);
  const estimatedMinutes = pages.length;
  const selectedModeOptions = ['Improve Dialogue', 'Strengthen Conflict', 'Tighten Action', 'Check Continuity', 'Suggest Alternatives'];

  return (
    <div className={`${styles.screenplayApp} ${theme === 'dark' ? styles.dark : ''} ${focused ? styles.focused : ''}`}>
      {script.production_type === 'documentary' && (
        <p className={styles.documentaryNotice}>
          Screenplay mode is intended for scripted material. A documentary narration/scene-script mode will come later; you can still write here.
        </p>
      )}
      {!focused && (
        <header className={styles.toolbar}>
          <div className={styles.title}>
            <Link href="/projects">Projects</Link><span>/</span><strong>{script.project_title} · Screenplay</strong>
          </div>
          <div className={styles.toolbarActions}>
            <span className={styles.saveStatus} aria-live="polite">{saving ? 'Saving…' : announcement}</span>
            <button type="button" onClick={undo} disabled={!undoStack.current.length} aria-label="Undo">↶ Undo</button>
            <button type="button" onClick={redo} disabled={!redoStack.current.length} aria-label="Redo">↷ Redo</button>
            <button type="button" onClick={() => setView('edit')} aria-pressed={view === 'edit'}>Edit</button>
            <button type="button" onClick={() => setView('preview')} aria-pressed={view === 'preview'}>Page Preview</button>
            <button type="button" onClick={() => setTheme(theme === 'warm' ? 'dark' : 'warm')}>{theme === 'warm' ? 'Dark editor' : 'Light editor'}</button>
            <button type="button" onClick={() => setFocused(true)}>Focus</button>
            <button type="button" onClick={() => setCollapsed(!collapsed)}>{collapsed ? 'Show navigator' : 'Hide navigator'}</button>
            <button type="button" onClick={() => { setSplit(!split); if (!story && !split) void api.getStory(projectId).then(setStory); }}>
              {split ? 'Hide Story Bible' : 'Split · Story Bible'}
            </button>
            <button type="button" onClick={() => void exportPdf()}>Print / Save PDF</button>
            <button type="button" onClick={() => void exportFountain()}>Export Fountain</button>
            <button type="button" onClick={() => void persist('manual', versionLabel || 'Manual version')}>Save version</button>
          </div>
        </header>
      )}
      {focused && <button className={styles.exitFocus} onClick={() => setFocused(false)}>Exit focus · Esc</button>}
      {error && <p className={styles.error} role="alert">{error}</p>}
      <div className={`${styles.workspace} ${collapsed || focused ? styles.noNavigator : ''} ${split ? styles.split : ''}`}>
        {!collapsed && !focused && <aside className={styles.navigator}>
          <details open>
            <summary>Scenes ({scenes.length})</summary>
            <ol>
              {scenes.map((scene) => (
                <li key={scene.id} draggable onDragStart={() => setDraggedScene(scene.id)}
                  onDragOver={(event) => event.preventDefault()}
                  onDrop={() => { if (draggedScene) reorderScene(draggedScene, scene.id); setDraggedScene(null); }}>
                  <button onClick={() => { document.getElementById(`element-${scene.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }); focusElement(scene.id); }}>
                    {scene.text || 'Untitled scene'}
                  </button>
                </li>
              ))}
            </ol>
          </details>
          <details open>
            <summary>Characters ({characters.length})</summary>
            <ul>{characters.map(([character, count]) => (
              <li key={character}>
                <button onClick={() => {
                  const characterLines = script.elements.filter((element) => element.type === 'character'
                    && element.text.replace(/\s*\(CONT'D\)$/i, '') === character);
                  const activeIndex = script.elements.findIndex((element) => element.id === activeElementId);
                  const node = characterLines.find((element) => script.elements.indexOf(element) > activeIndex) ?? characterLines[0];
                  if (node) { document.getElementById(`element-${node.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }); focusElement(node.id); }
                }}>{character} <small>{count} lines</small></button>
              </li>
            ))}</ul>
          </details>
          <details>
            <summary>Find & Replace</summary>
            <input aria-label="Find text" placeholder="Find" value={findText} onChange={(event) => setFindText(event.target.value)} />
            <input aria-label="Replace with" placeholder="Replace with" value={replaceText} onChange={(event) => setReplaceText(event.target.value)} />
            <label><input type="checkbox" checked={caseSensitive} onChange={(event) => setCaseSensitive(event.target.checked)} /> Case-sensitive</label>
            <div className={styles.buttonRow}><button onClick={() => replaceAll(false)}>Replace one</button><button onClick={() => replaceAll(true)}>Replace all</button></div>
          </details>
          <details>
            <summary>Versions</summary>
            <input value={versionLabel} onChange={(event) => setVersionLabel(event.target.value)} placeholder="Version label" aria-label="Version label" />
            <button onClick={() => void persist('manual', versionLabel || 'Manual version')}>Save current version</button>
            <ul>{versions.map((version) => (
              <li key={version.id}>
                <button onClick={() => setCompareVersion(version)}>{version.label}<small>{new Date(version.created_at).toLocaleString()}</small></button>
                <button onClick={() => void restoreVersion(version)} aria-label={`Restore ${version.label}`}>Restore</button>
              </li>
            ))}</ul>
          </details>
          <details>
            <summary>Import Fountain / text</summary>
            <input type="file" accept=".fountain,.txt,text/plain" onChange={(event) => void onImportFile(event)} />
            <textarea aria-label="Paste Fountain or screenplay text" value={importText} onChange={(event) => setImportText(event.target.value)} />
            <button onClick={() => void previewImport()}>Preview import</button>
            {importPreview && <div className={styles.importPreview}>
              <p>{importPreview.length} elements detected. Replacing will first preserve a version.</p>
              {importTitlePage && Object.entries(importTitlePage).some(([, value]) => value) && (
                <p>Title page: {importTitlePage.title || script.project_title} · {importTitlePage.author || 'Writer not specified'}</p>
              )}
              <button onClick={() => void commitImport()}>Commit import</button>
              <button onClick={() => setImportPreview(null)}>Cancel</button>
              <pre>{importPreview.slice(0, 30).map((item) => `${typeNames[item.type]}: ${item.text}`).join('\n')}</pre>
            </div>}
          </details>
          <details>
            <summary>Selected text assist</summary>
            <textarea aria-label="Selected text" value={selectedText} readOnly placeholder="Select text in the script to populate this field." />
            {selectedModeOptions.map((option) => <button key={option} onClick={() => requestSelected(option)} disabled={!selectionTarget || selectedText.length > 3000}>{option}</button>)}
          </details>
        </aside>}
        <main className={styles.editorColumn} ref={editorColumnRef}>
          <div className={styles.stats}>
            <span>{pages.length} pages</span><span>{wordsIn(script.elements)} words</span><span>{scenes.length} scenes</span>
            <span>About {estimatedMinutes} min{targetMatch ? ` · target ${targetMatch[1]}–${targetMatch[2]}` : script.expected_duration ? ` · target ${script.expected_duration}` : ''}</span>
          </div>
          <section className={`${styles.pageCanvas} ${view === 'preview' ? styles.previewMode : ''}`} aria-label="Screenplay editor"
            style={{ '--page-zoom': pageZoom } as CSSProperties & { '--page-zoom': number }}>
            {view === 'edit' ? (
              <>
                <TitlePage
                  script={script}
                  updateTitle={updateTitle}
                  updateInclude={updateIncludeTitlePage}
                  updateSetting={updateSetting}
                />
                <div className={styles.editPage}>
                  {script.elements.map((element, index) => (
                    <div className={`${styles.elementRow} ${styles[element.type]}`} key={element.id}>
                      <span className={styles.elementType}>{typeNames[element.type]} · ⌘/Ctrl+1–6</span>
                      {element.type === 'page_break' ? (
                        <button className={styles.pageBreak} onClick={() => updateScript((current) => ({
                          ...current, elements: current.elements.filter((item) => item.id !== element.id),
                        }))}>Manual page break · remove</button>
                      ) : (
                        <textarea
                          id={`element-${element.id}`}
                          ref={(node) => { if (node) textareas.current.set(element.id, node); else textareas.current.delete(element.id); }}
                          value={element.text}
                          rows={Math.max(1, element.text.split('\n').length)}
                          spellCheck={element.type === 'action' || element.type === 'dialogue'}
                          aria-label={`${typeNames[element.type]} element`}
                          onChange={(event) => changeElement(element.id, event.target.value)}
                          onKeyDown={(event) => onEditorKey(event, index, element)}
                          onBlur={() => { if (saveTimer.current) clearTimeout(saveTimer.current); void persist(); }}
                          onFocus={() => setActiveElementId(element.id)}
                          onSelect={(event) => {
                            const { selectionStart, selectionEnd, value } = event.currentTarget;
                            const selection = value.slice(selectionStart, selectionEnd);
                            if (selection) {
                              setSelectedText(selection);
                              setSelectionTarget({
                                element_id: element.id,
                                start: selectionStart,
                                end: selectionEnd,
                                text: selection,
                              });
                            }
                          }}
                        />
                      )}
                      {activeElementId === element.id && suggestionsFor(element).length > 0 && (
                        <div className={styles.autocomplete} aria-label={`${typeNames[element.type]} suggestions`}>
                          {suggestionsFor(element).slice(0, 12).map((suggestion) => (
                            <button key={suggestion} type="button" onMouseDown={(event) => event.preventDefault()}
                              onClick={() => { changeElement(element.id, suggestion); focusElement(element.id, true); }}>
                              {suggestion}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                  <div className={styles.editorEnd}>
                    <button onClick={() => insertAfter(script.elements.length - 1, 'scene_heading')}>+ Scene heading</button>
                    <button onClick={() => insertAfter(script.elements.length - 1, 'action')}>+ Action</button>
                    <button onClick={() => insertAfter(script.elements.length - 1, 'page_break')}>+ Page break</button>
                  </div>
                </div>
              </>
            ) : (
              <>
                {script.settings.include_title_page !== false && <PreviewTitlePage script={script} />}
                {pages.map((page, pageIndex) => <article className={styles.printPage} key={pageIndex}>
                  {pageIndex + (script.settings.include_title_page !== false ? 2 : 1) > 1
                    && <span className={styles.pageNumber}>{pageIndex + (script.settings.include_title_page !== false ? 2 : 1)}.</span>}
                  {script.settings.watermark && <span className={styles.watermark}>{script.settings.watermark}</span>}
                  {page.map((element) => <PreviewElement
                    key={element.id}
                    element={element}
                    showContd={script.settings.show_contd !== false}
                  />)}
                </article>)}
              </>
            )}
          </section>
        </main>
        {split && <aside className={styles.storyPanel}>
          <h2>Approved Story Bible</h2>
          {story?.approved_versions.length ? (
            <pre>{JSON.stringify(story.approved_versions[0].snapshot, null, 2)}</pre>
          ) : <p>No approved Story Bible yet. The panel is read-only.</p>}
        </aside>}
      </div>
      {compareVersion && <div className={styles.modalBackdrop} role="presentation" onClick={() => setCompareVersion(null)}>
        <section className={styles.compareModal} role="dialog" aria-modal="true" aria-label="Compare screenplay version" onClick={(event) => event.stopPropagation()}>
          <header><h2>{compareVersion.label}</h2><button onClick={() => setCompareVersion(null)}>Close</button></header>
          <div className={styles.compareColumns}>
            <div><h3>Current</h3><pre>{script.elements.map((item) => `${typeNames[item.type]}: ${item.text}`).join('\n')}</pre></div>
            <div><h3>Saved version</h3><pre>{compareVersion.elements.map((item) => `${typeNames[item.type]}: ${item.text}`).join('\n')}</pre></div>
          </div>
        </section>
      </div>}
      <div className={styles.printOnly}>
        {script.settings.include_title_page !== false && <PreviewTitlePage script={script} />}
        {pages.map((page, pageIndex) => <article className={styles.printPage} key={pageIndex}>
          {pageIndex + (script.settings.include_title_page !== false ? 2 : 1) > 1
            && <span className={styles.pageNumber}>{pageIndex + (script.settings.include_title_page !== false ? 2 : 1)}.</span>}
          {script.settings.watermark && <span className={styles.watermark}>{script.settings.watermark}</span>}
          {page.map((element) => <PreviewElement
            key={element.id}
            element={element}
            showContd={script.settings.show_contd !== false}
          />)}
        </article>)}
      </div>
    </div>
  );
}

function TitlePage({
  script,
  updateTitle,
  updateInclude,
  updateSetting,
}: {
  script: Screenplay;
  updateTitle: (key: keyof Screenplay['title_page'], value: string) => void;
  updateInclude: (include: boolean) => void;
  updateSetting: (key: keyof Screenplay['settings'], value: boolean | string) => void;
}) {
  const fields: Array<[keyof Screenplay['title_page'], string]> = [
    ['title', 'Title'], ['credit', 'Written by'], ['author', 'Writer name'], ['draft_date', 'Draft date'],
    ['email', 'Email'], ['phone', 'Phone'], ['address', 'Address'], ['registration', 'WGA / registration number'],
  ];
  return <section className={styles.titlePageForm} aria-label="Title page">
    <h2>Title page</h2>
    {fields.map(([key, label]) => <label key={key}>{label}<input value={script.title_page[key] ?? ''} onChange={(event) => updateTitle(key, event.target.value)} /></label>)}
    <label>Contact information<input value={script.title_page.contact ?? ''} onChange={(event) => updateTitle('contact', event.target.value)} /></label>
    <label className={styles.checkbox}><input type="checkbox" checked={script.settings.include_title_page !== false}
      onChange={(event) => updateInclude(event.target.checked)} /> Include title page in preview and exports</label>
    <label className={styles.checkbox}><input type="checkbox" checked={script.settings.show_contd !== false}
      onChange={(event) => updateSetting('show_contd', event.target.checked)} /> Show (CONT&apos;D) / (MORE)</label>
    <label>PDF watermark<input value={script.settings.watermark ?? ''}
      onChange={(event) => updateSetting('watermark', event.target.value)} placeholder="Optional reader name or text" /></label>
  </section>;
}

function PreviewTitlePage({ script }: { script: Screenplay }) {
  const title = script.title_page;
  return <article className={styles.titlePreview}>
    <div><strong>{title.title || script.project_title}</strong><p>{title.credit || 'Written by'}</p><p>{title.author}</p><p>{title.draft_date}</p></div>
    <footer>{[title.contact, title.email, title.phone, title.address, title.registration].filter(Boolean).join('\n')}</footer>
  </article>;
}

function PreviewElement({ element, showContd }: { element: ScreenplayElement; showContd: boolean }) {
  const className = `${styles.previewElement} ${styles[element.type]}`;
  if (element.type === 'page_break') return null;
  if (element.type === 'scene_heading') return <p className={className}>{element.text.toUpperCase()}</p>;
  if (element.type === 'character') {
    const text = showContd ? element.text : element.text.replace(/\s*\(CONT'D\)$/i, '');
    return <p className={className}>{text.toUpperCase()}</p>;
  }
  if (element.type === 'transition') return <p className={className}>{element.text.toUpperCase()}</p>;
  if (element.type === 'dialogue') return <p className={className}>{element.text}</p>;
  if (element.type === 'parenthetical') return <p className={className}>{element.text}</p>;
  if (element.type === 'centered_text') return <p className={className}>{element.text}</p>;
  return <p className={className}>{element.text}</p>;
}
