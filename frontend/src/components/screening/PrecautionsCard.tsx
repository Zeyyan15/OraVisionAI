/**
 * OraVisionAI — Patient Precautions
 *
 * Shows precautions for the leading screening finding. No medicines or doses.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Check, ShieldCheck, Siren, Stethoscope } from 'lucide-react';
import { getPrecautions, PatientPrecautions } from '../../api/knowledgeEndpoints';
import { Button } from '../ui/Button';
import { LoadingSkeleton } from '../feedback/LoadingSkeleton';

const WarningList: React.FC<{ title: string; items: string[]; icon: React.ElementType; tone: string }> = ({
  title,
  items,
  icon: Icon,
  tone,
}) => (
  <div className={`rounded-xl border p-4 ${tone}`}>
    <h4 className="flex items-center gap-2 text-sm font-semibold">
      <Icon className="h-4 w-4 shrink-0" />
      {title}
    </h4>
    <ul className="mt-2 list-disc space-y-1 pl-6 text-sm leading-relaxed text-slate-700">
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  </div>
);

export const PrecautionsCard: React.FC<{ condition: string }> = ({ condition }) => {
  const [data, setData] = useState<PatientPrecautions | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(() => {
    let active = true;
    setData(null);
    setFailed(false);
    getPrecautions(condition)
      .then((result) => active && setData(result))
      .catch(() => active && setFailed(true));
    return () => {
      active = false;
    };
  }, [condition]);

  useEffect(() => load(), [load]);

  if (failed) {
    return (
      <section className="results-panel" role="alert">
        <p className="text-sm text-slate-700">
          Your precautions could not be loaded. Please try again, and speak to a dentist about this result.
        </p>
        <Button type="button" variant="outline" size="sm" className="mt-3" onClick={load}>
          Try again
        </Button>
      </section>
    );
  }

  if (!data) return <LoadingSkeleton variant="card" count={1} />;

  return (
    <section className="results-panel space-y-4" aria-label="Your precautions">
      <div className="results-panel-heading">
        <span className="results-icon">
          <ShieldCheck className="h-5 w-5" />
        </span>
        <div>
          <h3>Your precautions</h3>
          <p>Based on the leading screening finding: {data.condition_name}.</p>
        </div>
      </div>

      {data.urgent && (
        <div className="flex items-start gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-rose-900">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
          <p className="text-sm font-semibold leading-relaxed">{data.urgent}</p>
        </div>
      )}

      <ul className="space-y-2.5">
        {data.precautions.map((item) => (
          <li key={item} className="flex items-start gap-3 text-sm leading-relaxed text-slate-700">
            <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-50 text-[#087f70]">
              <Check className="h-3.5 w-3.5" />
            </span>
            {item}
          </li>
        ))}
      </ul>

      {(data.see_a_dentist.length > 0 || data.emergency.length > 0) && (
        <div className="grid gap-3 md:grid-cols-2">
          {data.see_a_dentist.length > 0 && (
            <WarningList
              title="See a dentist if"
              items={data.see_a_dentist}
              icon={Stethoscope}
              tone="border-amber-200 bg-amber-50/60 text-amber-900"
            />
          )}
          {data.emergency.length > 0 && (
            <WarningList
              title="Get emergency help if"
              items={data.emergency}
              icon={Siren}
              tone="border-rose-200 bg-rose-50/60 text-rose-900"
            />
          )}
        </div>
      )}

      <div className="results-footnote">
        <ShieldCheck className="h-4 w-4 shrink-0" />
        <ul className="space-y-1">
          {data.general.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </div>
    </section>
  );
};
