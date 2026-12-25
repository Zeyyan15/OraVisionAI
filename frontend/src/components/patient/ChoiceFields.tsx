import { useState } from 'react';
import { Check, Plus } from 'lucide-react';

export interface Choice {
  value: string;
  label: string;
}

function Chip({ type, name, label, checked, onChange }: { type: 'radio' | 'checkbox'; name: string; label: string; checked: boolean; onChange: () => void }) {
  return (
    <label className={`ob-chip${checked ? ' is-selected' : ''}`}>
      <input type={type} name={name} checked={checked} onChange={onChange} />
      {checked && <Check size={14} aria-hidden="true" />}
      {label}
    </label>
  );
}

function FieldError({ message }: { message?: string }) {
  return message ? <p className="ob-error" role="alert">{message}</p> : null;
}

/** Pick exactly one answer. */
export function SingleChoice({ legend, name, options, value, onChange, error }: { legend: string; name: string; options: Choice[]; value: string; onChange: (value: string) => void; error?: string }) {
  return (
    <fieldset>
      <legend>{legend}</legend>
      <div className="ob-chips">
        {options.map((option) => (
          <Chip key={option.value} type="radio" name={name} label={option.label} checked={value === option.value} onChange={() => onChange(option.value)} />
        ))}
      </div>
      <FieldError message={error} />
    </fieldset>
  );
}

/**
 * Pick any number of answers, add your own, or choose "None".
 * A value of null means unanswered; an empty list means "None".
 */
export function MultiChoice({ legend, name, options, value, onChange, noneLabel, addLabel, error }: { legend: string; name: string; options: string[]; value: string[] | null; onChange: (value: string[] | null) => void; noneLabel: string; addLabel: string; error?: string }) {
  const [draft, setDraft] = useState('');
  const selected = value ?? [];
  const allOptions = [...options, ...selected.filter((item) => !options.includes(item))];

  const toggle = (item: string) => {
    const next = selected.includes(item) ? selected.filter((entry) => entry !== item) : [...selected, item];
    onChange(next.length ? next : null);
  };

  const addDraft = () => {
    const text = draft.trim();
    if (!text) return;
    const known = allOptions.find((item) => item.toLowerCase() === text.toLowerCase());
    const item = known ?? text;
    if (!selected.includes(item)) onChange([...selected, item]);
    setDraft('');
  };

  return (
    <fieldset>
      <legend>{legend}</legend>
      <div className="ob-chips">
        <Chip type="checkbox" name={name} label={noneLabel} checked={value !== null && value.length === 0} onChange={() => onChange(value !== null && value.length === 0 ? null : [])} />
        {allOptions.map((item) => (
          <Chip key={item} type="checkbox" name={name} label={item} checked={selected.includes(item)} onChange={() => toggle(item)} />
        ))}
      </div>
      <div className="ob-add">
        <input
          type="text"
          value={draft}
          maxLength={120}
          aria-label={addLabel}
          placeholder={addLabel}
          onChange={(event) => setDraft(event.target.value)}
          onBlur={addDraft}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault();
              addDraft();
            }
          }}
        />
        <button type="button" onClick={addDraft}><Plus size={16} aria-hidden="true" /> Add</button>
      </div>
      <FieldError message={error} />
    </fieldset>
  );
}
