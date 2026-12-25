/**
 * OraVisionAI — Dentist Clinical Reference
 *
 * The complete knowledge source for all seven conditions, with the AI finding selected
 * first. The backend only returns this text to approved dentists.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, BookOpen } from 'lucide-react';
import { ClinicalKnowledge, createAISummary, getClinicalKnowledge } from '../../api/knowledgeEndpoints';
import { AISummaryPanel, AISummaryState } from './AISummaryPanel';
import { TreatmentTable } from './TreatmentTable';
import { formatScore } from '../../utils/review';
import { ProbabilityItem } from '../../types/screening';
import { Button } from '../ui/Button';
import { LoadingSkeleton } from '../feedback/LoadingSkeleton';

export interface ClinicalReferenceProps {
  /** Class code or class name of the leading AI finding, when reviewing a screening. */
  predicted?: string;
  probabilities?: ProbabilityItem[];
}

export const ClinicalReference: React.FC<ClinicalReferenceProps> = ({ predicted, probabilities }) => {
  const [knowledge, setKnowledge] = useState<ClinicalKnowledge | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [chosen, setChosen] = useState<string | null>(null);
  const [view, setView] = useState<'reference' | 'summary'>('reference');
  // Kept per condition so switching tabs does not spend another request.
  const [summaries, setSummaries] = useState<Record<string, AISummaryState>>({});

  const summarise = async (code: string, confidence?: number) => {
    const update = (next: AISummaryState) => setSummaries((all) => ({ ...all, [code]: next }));
    update({ loading: true, data: summaries[code]?.data });
    try {
      update({ data: await createAISummary(code, confidence) });
    } catch (err: unknown) {
      update({
        data: summaries[code]?.data,
        error: err instanceof Error ? err.message : 'The AI summary could not be written.',
      });
    }
  };

  const load = useCallback(() => {
    let active = true;
    setError(null);
    getClinicalKnowledge()
      .then((result) => active && setKnowledge(result))
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load the clinical reference.');
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => load(), [load]);

  if (error) {
    return (
      <section className="results-panel" role="alert">
        <p className="text-sm text-slate-700">{error}</p>
        <Button type="button" variant="outline" size="sm" className="mt-3" onClick={load}>
          Try again
        </Button>
      </section>
    );
  }

  if (!knowledge) return <LoadingSkeleton variant="card" count={1} />;

  const finding = knowledge.conditions.find(
    (item) => item.class_code === predicted || item.condition_name === predicted,
  );
  const selected =
    knowledge.conditions.find((item) => item.class_code === chosen) || finding || knowledge.conditions[0];
  const scoreFor = (code: string, name: string) =>
    probabilities?.find((item) => item.class_code === code || item.class_name === name)?.probability;

  return (
    <section className="results-panel space-y-4" aria-label="Clinical reference">
      <div className="results-panel-heading">
        <span className="results-icon">
          <BookOpen className="h-5 w-5" />
        </span>
        <div>
          <h3>Clinical reference</h3>
          <p>Treatments, escalation and follow-up for all seven conditions.</p>
        </div>
        <span className="results-chip ml-auto shrink-0">Dentists only</span>
      </div>

      <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50/70 p-3.5 text-xs leading-relaxed text-amber-900">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
        <p>
          Reference text that has not been clinically reviewed and cites no sources. Verify medicines, doses and
          thresholds against current guidelines and this patient&rsquo;s history before prescribing.
        </p>
      </div>

      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Conditions">
        {knowledge.conditions.map((item) => {
          const active = item.class_code === selected.class_code;
          const score = scoreFor(item.class_code, item.condition_name);
          return (
            <button
              key={item.class_code}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setChosen(item.class_code)}
              className={`rounded-xl border px-3 py-2 text-xs font-semibold ${
                active
                  ? 'border-[#087f70] bg-[#087f70] text-white'
                  : 'border-slate-200 bg-white text-slate-700 hover:bg-emerald-50'
              }`}
            >
              {item.condition_name}
              {score !== undefined && <span className="ml-1.5 font-normal tabular-nums">{formatScore(score)}</span>}
              {item.class_code === finding?.class_code && (
                <span className={`ml-1.5 rounded-md px-1.5 py-0.5 text-[10px] ${active ? 'bg-white/20' : 'bg-emerald-100 text-emerald-900'}`}>
                  AI finding
                </span>
              )}
            </button>
          );
        })}
      </div>

      <div role="tabpanel" aria-label={selected.condition_name} className="space-y-4">
        <h4 className="text-base font-semibold text-[#173f38]">{selected.source_title}</h4>

        {selected.alerts.map((alert) => (
          <p key={alert} className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-sm font-semibold text-rose-900">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            {alert}
          </p>
        ))}

        {/* One view at a time, so the same treatments are never listed twice. */}
        <div className="flex gap-2" role="group" aria-label="Reference view">
          {([['reference', 'Reference table'], ['summary', 'AI summary']] as const).map(([id, label]) => (
            <button key={id} type="button" aria-current={view === id} onClick={() => setView(id)}
              className={`rounded-lg border px-4 py-2 text-sm font-semibold ${view === id ? 'border-slate-900 bg-slate-900 text-white' : 'border-slate-200 bg-white text-slate-700'}`}>
              {label}
            </button>
          ))}
        </div>

        {view === 'summary' ? (
          <AISummaryPanel
            state={summaries[selected.class_code]}
            onGenerate={() => summarise(selected.class_code, scoreFor(selected.class_code, selected.condition_name))}
          />
        ) : (<>
        <TreatmentTable groups={selected.treatments} />

        <div className="gap-3 md:columns-2">
          {selected.sections.filter((section) => !selected.treatment_sections.includes(section.title)).map((section) => (
            <div key={section.title} className="mb-3 break-inside-avoid rounded-xl border border-slate-200 bg-slate-50/60 p-4">
              <h5 className="text-xs font-bold tracking-wide text-[#087f70]">{section.title}</h5>
              {section.text && <p className="mt-1.5 text-sm leading-relaxed text-slate-700">{section.text}</p>}
              {section.groups.map((group, index) => (
                <div key={group.title || index} className="mt-2">
                  {group.title && <p className="text-sm font-semibold text-slate-800">{group.title}</p>}
                  {group.items.length > 0 && (
                    <ul className="mt-1 list-disc space-y-1 pl-5 text-sm leading-relaxed text-slate-700">
                      {group.items.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          ))}
        </div>

        </>)}

        <details className="text-sm text-slate-600">
          <summary className="cursor-pointer">Technical details</summary>
          <p className="pt-2">Source: {knowledge.source}</p>
        </details>
      </div>
    </section>
  );
};
