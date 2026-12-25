/**
 * OraVisionAI — Attach one PDF or Word document (click or drag and drop).
 */

import React, { useId, useState } from 'react';
import { FileText, Paperclip, Upload, X } from 'lucide-react';
import { ACCEPTED_DOCUMENTS, checkDocument, fileSize } from '../../utils/credentialDocument';

interface DocumentPickerProps {
  file: File | null;
  onChange: (file: File | null) => void;
  error?: string;
}

export const DocumentPicker: React.FC<DocumentPickerProps> = ({ file, onChange, error }) => {
  const id = useId();
  const [rejected, setRejected] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  const choose = (chosen: File | undefined) => {
    if (!chosen) return;
    const problem = checkDocument(chosen);
    setRejected(problem);
    if (!problem) onChange(chosen);
  };

  return (
    <div>
      {file ? (
        <div className="flex items-center gap-3 rounded-xl border border-emerald-200 bg-emerald-50/70 p-3">
          <FileText className="h-6 w-6 shrink-0 text-[#087f75]" />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-slate-900">{file.name}</p>
            <p className="text-xs text-slate-500">{fileSize(file.size)}</p>
          </div>
          <button type="button" onClick={() => { setRejected(null); onChange(null); }} aria-label={`Remove ${file.name}`} className="rounded-lg p-1.5 text-slate-500 hover:text-rose-600">
            <X className="h-4 w-4" />
          </button>
        </div>
      ) : (
        <label
          htmlFor={id}
          onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => { event.preventDefault(); setDragging(false); choose(event.dataTransfer.files[0]); }}
          className={`flex cursor-pointer flex-col items-center gap-1.5 rounded-xl border-2 border-dashed px-4 py-5 text-center transition-colors focus-within:border-[#087f75] ${
            dragging ? 'border-[#087f75] bg-emerald-50' : 'border-[#cfe4d9] bg-white hover:bg-emerald-50/60'
          }`}
        >
          <Upload className="h-6 w-6 text-[#087f75]" aria-hidden="true" />
          <span className="flex items-center gap-1.5 text-sm font-semibold text-[#173d3b]">
            <Paperclip className="h-3.5 w-3.5" aria-hidden="true" />
            Attach PDF or Word file
          </span>
          <span className="text-xs text-slate-500">Click to choose or drop it here. Up to 10 MB.</span>
          <input
            id={id}
            type="file"
            accept={ACCEPTED_DOCUMENTS}
            className="sr-only"
            onChange={(event) => { choose(event.target.files?.[0]); event.target.value = ''; }}
          />
        </label>
      )}
      {(rejected || error) && <p role="alert" className="mt-1.5 text-xs font-medium text-rose-600">{rejected || error}</p>}
    </div>
  );
};
