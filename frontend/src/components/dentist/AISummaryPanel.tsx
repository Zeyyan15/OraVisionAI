/**
 * OraVisionAI — AI Clinical Summary
 *
 * Optional language-model summary of the reference text for one condition.
 */

import React from 'react';
import { AlertTriangle, Sparkles } from 'lucide-react';
import { AISummary } from '../../api/knowledgeEndpoints';
import { Button } from '../ui/Button';

export interface AISummaryState {
  loading?: boolean;
  data?: AISummary;
  error?: string;
}

const inline = (text: string) =>
  text.split(/\*\*(.+?)\*\*/g).map((part, index) => (index % 2 ? <strong key={index}>{part}</strong> : part));

/** Renders the small Markdown subset the model is asked for. Output is always plain React text. */
const SummaryText: React.FC<{ text: string }> = ({ text }) => {
  const blocks: React.ReactNode[] = [];
  let bullets: string[] = [];
  const flush = () => {
    if (!bullets.length) return;
    blocks.push(
      <ul key={blocks.length} className="list-disc space-y-1 pl-5">
        {bullets.map((item, index) => (
          <li key={index}>{inline(item)}</li>
        ))}
      </ul>,
    );
    bullets = [];
  };

  for (const raw of text.split('\n')) {
    const line = raw.trim();
    const bullet = line.match(/^[-*•]\s+(.*)$/);
    if (bullet) {
      bullets.push(bullet[1]);
      continue;
    }
    flush();
    if (!line || /^(-{3,}|\*{3,})$/.test(line)) continue;
    const heading = line.match(/^#{1,6}\s+(.*)$/);
    blocks.push(
      heading ? (
        <h5 key={blocks.length} className="pt-1 font-semibold text-[#173f38]">
          {inline(heading[1])}
        </h5>
      ) : (
        <p key={blocks.length}>{inline(line)}</p>
      ),
    );
  }
  flush();
  return <div className="space-y-2 break-words text-sm leading-relaxed text-slate-700">{blocks}</div>;
};

export const AISummaryPanel: React.FC<{ state?: AISummaryState; onGenerate: () => void }> = ({ state, onGenerate }) => {
  const { loading, data, error } = state || {};

  return (
    <div className="space-y-3 rounded-xl border border-emerald-200 bg-emerald-50/40 p-4" aria-label="AI summary" aria-busy={loading}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 flex-1">
          <p className="flex items-center gap-2 text-sm font-semibold text-slate-800">
            <Sparkles className="h-4 w-4 text-[#087f70]" />
            AI summary
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Written by an online AI service from the reference text and model score. No patient details are sent.
          </p>
        </div>
        <Button type="button" variant="outline" size="sm" onClick={onGenerate} loading={loading}>
          {data ? 'Write again' : 'Write summary'}
        </Button>
      </div>

      {error && (
        <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-900">
          {error}
        </p>
      )}

      {data && (
        <div className="space-y-3 border-t border-emerald-200/70 pt-3">
          {data.unverified_figures.length > 0 && (
            <p role="alert" className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm font-semibold text-rose-900">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              These figures are not in the reference text. Do not rely on them: {data.unverified_figures.join(', ')}
            </p>
          )}
          <SummaryText text={data.summary} />
          <p className="text-sm text-slate-600">AI can make mistakes. Check it against the reference table.</p>
          <details className="text-sm text-slate-600">
            <summary className="cursor-pointer">Technical details</summary>
            <p className="pt-2">Written by {data.provider} ({data.model}).</p>
            {data.skipped_models.length > 0 && <p>Backup used because: {data.skipped_models.join('; ')}.</p>}
          </details>
        </div>
      )}
    </div>
  );
};
