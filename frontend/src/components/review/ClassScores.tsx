import React, { useState } from 'react';
import { ProbabilityItem } from '../../types/screening';
import { Button } from '../ui/Button';
import { className, findingTone, formatScore, rankScores, Tone } from '../../utils/review';

const BARS: Record<Tone, string> = { red: 'bg-rose-500', amber: 'bg-amber-500', green: 'bg-emerald-500', neutral: 'bg-slate-400' };

/** The three highest class scores, with the rest on request. */
export const ClassScores: React.FC<{ probabilities: ProbabilityItem[] }> = ({ probabilities }) => {
  const [all, setAll] = useState(false);
  const { ranked, lowSeparation } = rankScores(probabilities);
  const shown = all ? ranked : ranked.slice(0, 3);

  return (
    <div className="space-y-4">
      <ol className="space-y-2" aria-label="Class scores">
        {shown.map((item, index) => (
          <li key={item.class_code || item.class_name} className="grid grid-cols-[minmax(0,12rem)_1fr_5rem] items-center gap-4 text-sm">
            <span className="truncate text-slate-800">{className(item)}</span>
            <span className="h-2 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
              <span
                className={`block h-full rounded-full ${index === 0 || (index === 1 && lowSeparation) ? BARS[findingTone(item.class_code, lowSeparation)] : BARS.neutral}`}
                style={{ width: `${item.probability * 100}%` }}
              />
            </span>
            <span className="text-right font-semibold tabular-nums text-slate-900">{formatScore(item.probability)}</span>
          </li>
        ))}
      </ol>
      {ranked.length > 3 && (
        <Button type="button" variant="outline" size="sm" className="!text-sm !font-semibold" onClick={() => setAll(!all)}>
          {all ? 'Show top 3' : `Show all ${ranked.length}`}
        </Button>
      )}
      <p className="text-sm text-slate-600">Model scores rank the seven trained categories. They are not the chance of disease.</p>
    </div>
  );
};
