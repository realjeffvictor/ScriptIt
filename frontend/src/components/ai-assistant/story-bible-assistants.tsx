'use client';

import { useState } from 'react';

import {
  api,
  CharacterInput,
  StoryContext,
  StoryField,
  StoryOption,
  CharacterOption,
} from '@/lib/api';

export function StoryFieldAssistant({
  field,
  currentValue,
  context,
  onApply,
}: {
  field: StoryField;
  currentValue: string;
  context: StoryContext;
  onApply: (value: string) => void;
}) {
  const [options, setOptions] = useState<StoryOption[]>([]);
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  async function getOptions() {
    setError('');
    setOptions([]);
    setIsLoading(true);
    try {
      const response = await api.suggestStoryField({ field, current_value: currentValue, context });
      setOptions(response.options);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'AI options could not be generated.');
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="ai-assist">
      <button type="button" className="text-button ai-assist-trigger" disabled={isLoading} onClick={getOptions}>
        {isLoading ? 'Thinking…' : currentValue.trim() ? 'Explore improvements' : 'Explore options'}
      </button>
      {error && <p className="form-error ai-assist-error" role="alert">{error}</p>}
      {options.length > 0 && (
        <div className="ai-option-list" aria-live="polite">
          <p className="muted-copy ai-assist-hint">
            Choose an option to place it in your draft. You can edit it before saving.
          </p>
          {options.map((option, index) => (
            <article className="ai-option-card" key={`${field}-${index}`}>
              <p>{option.text}</p>
              <small><strong>Why it fits:</strong> {option.why_it_fits}</small>
              <button type="button" className="secondary-button" onClick={() => onApply(option.text)}>
                Use this option
              </button>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

export function CharacterProfileAssistant({
  currentCharacter,
  context,
  onApply,
}: {
  currentCharacter: CharacterInput;
  context: StoryContext;
  onApply: (value: CharacterInput) => void;
}) {
  const [options, setOptions] = useState<CharacterOption[]>([]);
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  async function getOptions() {
    setError('');
    setOptions([]);
    setIsLoading(true);
    try {
      const response = await api.suggestCharacterProfiles(currentCharacter, context);
      setOptions(response.options);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Character options could not be generated.');
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="ai-assist">
      <button type="button" className="text-button ai-assist-trigger" disabled={isLoading} onClick={getOptions}>
        {isLoading
          ? 'Thinking…'
          : Object.values(currentCharacter).some((value) => typeof value === 'string' && value.trim())
            ? 'Explore character improvements'
            : 'Explore character options'}
      </button>
      {error && <p className="form-error ai-assist-error" role="alert">{error}</p>}
      {options.length > 0 && (
        <div className="ai-option-list" aria-live="polite">
          <p className="muted-copy ai-assist-hint">
            Choosing a profile only updates this form. Review and edit the details before saving.
          </p>
          {options.map((option, index) => (
            <article className="ai-option-card" key={`character-${index}`}>
              <h4>{option.character.name}{option.character.role ? ` · ${option.character.role}` : ''}</h4>
              <p><strong>Goal:</strong> {option.character.goal || 'Not specified'}</p>
              <p><strong>Need:</strong> {option.character.internal_need || 'Not specified'}</p>
              <p><strong>Fear:</strong> {option.character.fear || 'Not specified'}</p>
              <p><strong>Arc:</strong> {option.character.arc || 'Not specified'}</p>
              <small><strong>Why it fits:</strong> {option.why_it_fits}</small>
              <button type="button" className="secondary-button" onClick={() => onApply(option.character)}>
                Use this profile
              </button>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
