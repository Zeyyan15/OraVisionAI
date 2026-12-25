import React, { useId, useState } from 'react';
import { ChevronDown } from 'lucide-react';

/** A closed-by-default section. Its content is created only after it is first opened. */
export const Collapsible: React.FC<{ title: string; hint?: string; children: React.ReactNode }> = ({ title, hint, children }) => {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [opened, setOpened] = useState(false);

  return (
    <section className="rounded-lg border border-slate-200 bg-white">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => { setOpen(!open); setOpened(true); }}
        className="flex w-full items-center gap-4 rounded-lg p-4 text-left"
      >
        <span className="min-w-0 flex-1">
          <span className="block text-base font-semibold text-slate-900">{title}</span>
          {hint && <span className="block text-sm text-slate-600">{hint}</span>}
        </span>
        <ChevronDown className={`h-6 w-6 shrink-0 text-slate-500 transition-transform ${open ? 'rotate-180' : ''}`} aria-hidden="true" />
      </button>
      <div id={id} hidden={!open} className="border-t border-slate-100 p-4">
        {opened && children}
      </div>
    </section>
  );
};
