import React from 'react';
import { TreatmentGroup } from '../../api/knowledgeEndpoints';

/** Treatments from the reference source, one group of rows for each goal. */
export const TreatmentTable: React.FC<{ groups: TreatmentGroup[] }> = ({ groups }) => (
  <div className="overflow-x-auto rounded-xl border border-slate-300" tabIndex={0} role="region" aria-label="Recommended treatments">
    <table className="w-full min-w-[640px] border-collapse text-left text-sm text-slate-900">
      <caption className="sr-only">Recommended treatments</caption>
      <thead className="bg-slate-100">
        <tr>
          {['Therapeutic goal', 'Medicine or procedure', 'Dose and frequency', 'Duration'].map((heading) => (
            <th key={heading} scope="col" className="border-b border-slate-300 px-4 py-2 font-semibold">{heading}</th>
          ))}
        </tr>
      </thead>
      {groups.map((group) => (
        <tbody key={group.goal} className="border-b border-slate-300 last:border-b-0">
          {group.rows.map((row, index) => (
            <tr key={`${row.medicine}-${index}`} className="border-t border-slate-200">
              {index === 0 && (
                <th scope="rowgroup" rowSpan={group.rows.length} className="w-1/5 border-r border-slate-200 px-4 py-2 align-top font-semibold">
                  {group.goal}
                </th>
              )}
              <td className="border-r border-slate-200 px-4 py-2 align-top font-semibold">{row.medicine}</td>
              <td className="border-r border-slate-200 px-4 py-2 align-top">{row.dose}</td>
              <td className={`px-4 py-2 align-top ${row.duration ? '' : 'text-slate-500'}`}>{row.duration || 'Not stated'}</td>
            </tr>
          ))}
        </tbody>
      ))}
    </table>
  </div>
);
