/**
 * OraVisionAI — Dentist Clinical Assessment
 *
 * Draft, finalize and lock. A locked assessment is shown as read-only text.
 */

import React, { useEffect, useState } from 'react';
import { Lock } from 'lucide-react';
import { Button } from '../ui/Button';
import { Alert } from '../ui/Alert';
import { Modal } from '../ui/Modal';
import { Input } from '../ui/Input';
import { DentistAssessment } from '../../types/dentist';

export interface DentistAssessmentFormData {
  clinical_observations: string;
  diagnosis_notes: string;
  treatment_recommendation: string;
  referral_needed: boolean;
  referral_specialty?: string | null;
}

/** Text offered from the AI result. Observations are never suggested: they must be the dentist's own. */
export interface AssessmentSuggestion {
  diagnosis_notes: string;
  treatment_recommendation: string;
}

export interface DentistAssessmentFormProps {
  assessment: DentistAssessment | null;
  isFinalized: boolean;
  savingDraft: boolean;
  finalizing: boolean;
  assessmentError: string | null;
  suggestion?: AssessmentSuggestion | null;
  onSaveDraft: (data: DentistAssessmentFormData) => Promise<unknown>;
  onFinalize: (data: DentistAssessmentFormData) => Promise<unknown>;
}

type TextField = 'clinical_observations' | 'diagnosis_notes' | 'treatment_recommendation';
const FIELDS: { key: TextField; label: string; placeholder: string; rows: number }[] = [
  { key: 'clinical_observations', label: 'Clinical observations', placeholder: 'What you see on examination', rows: 3 },
  { key: 'diagnosis_notes', label: 'Diagnosis', placeholder: 'Your impression and differentials', rows: 3 },
  { key: 'treatment_recommendation', label: 'Treatment recommendation', placeholder: 'Next steps, tests and follow-up', rows: 3 },
];

const valuesOf = (assessment: DentistAssessment | null): DentistAssessmentFormData => ({
  clinical_observations: assessment?.clinical_observations || '',
  diagnosis_notes: assessment?.diagnosis_notes || '',
  treatment_recommendation: assessment?.treatment_recommendation || '',
  referral_needed: Boolean(assessment?.referral_needed),
  referral_specialty: assessment?.referral_specialty || '',
});

export const DentistAssessmentForm: React.FC<DentistAssessmentFormProps> = ({
  assessment, isFinalized, savingDraft, finalizing, assessmentError, suggestion, onSaveDraft, onFinalize,
}) => {
  const [form, setForm] = useState<DentistAssessmentFormData>(() => valuesOf(assessment));
  const [confirming, setConfirming] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  // Reload only for a different record or a new lock state, so typing is never overwritten.
  useEffect(() => {
    setForm(valuesOf(assessment));
  }, [assessment?.id, assessment?.is_finalized]); // eslint-disable-line react-hooks/exhaustive-deps

  const set = (field: keyof DentistAssessmentFormData, value: string | boolean) => {
    setProblem(null);
    setForm((previous) => ({ ...previous, [field]: value }));
  };

  const complete = (): boolean => {
    const missing = FIELDS.find(({ key }) => !form[key].trim());
    if (missing) {
      setProblem(`${missing.label} is required.`);
      return false;
    }
    if (form.referral_needed && !form.referral_specialty?.trim()) {
      setProblem('Enter the referral specialty.');
      return false;
    }
    return true;
  };

  const run = async (action: (data: DentistAssessmentFormData) => Promise<unknown>) => {
    try {
      await action(form);
    } catch {
      // The error is shown through assessmentError.
    }
  };

  if (isFinalized) {
    const saved = valuesOf(assessment);
    const nothing = FIELDS.every(({ key }) => !saved[key].trim());
    return (
      <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-4" aria-label="Your assessment">
        <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
          <Lock className="h-4 w-4" aria-hidden="true" />Clinical assessment
        </h2>
        {nothing && (
          <Alert variant="warning" title="No notes were recorded">
            This assessment was locked before any clinical notes were written, so there is nothing to show.
          </Alert>
        )}
        {assessment?.patient_request_note && <PatientMessage text={assessment.patient_request_note} />}
        <dl className="space-y-4">
          {FIELDS.map(({ key, label }) => (
            <div key={key}>
              <dt className="text-sm text-slate-600">{label}</dt>
              <dd className="whitespace-pre-wrap break-words text-base text-slate-900">{saved[key] || 'Not recorded'}</dd>
            </div>
          ))}
          <div>
            <dt className="text-sm text-slate-600">Specialist referral</dt>
            <dd className="text-base text-slate-900">
              {saved.referral_needed ? `Required: ${saved.referral_specialty || 'specialty not stated'}` : 'Not indicated'}
            </dd>
          </div>
        </dl>
      </section>
    );
  }

  const busy = savingDraft || finalizing;
  return (
    <section className="space-y-4 rounded-lg border border-slate-200 bg-white p-4" aria-label="Your assessment">
      <h2 className="text-base font-semibold text-slate-900">Your assessment</h2>
      {assessment?.patient_request_note && <PatientMessage text={assessment.patient_request_note} />}

      {suggestion && (
        <div className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-4">
          <p className="text-sm font-semibold text-slate-900">AI suggestion</p>
          <p className="text-sm text-slate-700">{suggestion.diagnosis_notes}</p>
          <Button
            type="button" variant="outline" size="sm" className="!rounded-md !border-slate-300 !bg-white !text-sm !font-semibold"
            onClick={() => {
              setProblem(null);
              // Fills only empty boxes.
              setForm((previous) => ({
                ...previous,
                diagnosis_notes: previous.diagnosis_notes.trim() ? previous.diagnosis_notes : suggestion.diagnosis_notes,
                treatment_recommendation: previous.treatment_recommendation.trim() ? previous.treatment_recommendation : suggestion.treatment_recommendation,
              }));
            }}
          >
            Use as starting point
          </Button>
        </div>
      )}

      {FIELDS.map(({ key, label, placeholder, rows }) => (
        <div key={key} className="space-y-2">
          <label htmlFor={key} className="block text-sm font-semibold text-slate-900">{label}</label>
          <textarea
            id={key} rows={rows} value={form[key]} placeholder={placeholder}
            onChange={(event) => set(key, event.target.value)}
            className="w-full resize-y px-4 py-2 text-sm text-slate-900"
          />
        </div>
      ))}

      <label className="flex items-center gap-2 text-sm text-slate-900">
        <input type="checkbox" checked={form.referral_needed} onChange={(event) => set('referral_needed', event.target.checked)} className="h-4 w-4" />
        Specialist referral needed
      </label>
      {form.referral_needed && (
        <Input id="referral_specialty" label="Referral specialty" value={form.referral_specialty || ''} placeholder="e.g. Oral and maxillofacial surgery"
          onChange={(event) => set('referral_specialty', event.target.value)} />
      )}

      {(problem || assessmentError) && <p role="alert" className="text-sm font-semibold text-rose-700">{problem || assessmentError}</p>}

      <div className="flex flex-wrap justify-end gap-2">
        <Button type="button" variant="outline" size="sm" className="!rounded-md !border-slate-300 !bg-white !text-sm !font-semibold" disabled={busy} loading={savingDraft}
          onClick={() => complete() && void run(onSaveDraft)}>
          Save draft
        </Button>
        <Button type="button" size="sm" className="!rounded-md !text-sm !font-semibold" disabled={busy} loading={finalizing}
          onClick={() => complete() && setConfirming(true)}>
          Finalize
        </Button>
      </div>

      <Modal isOpen={confirming} onClose={() => setConfirming(false)} title="Finalize this assessment?" maxWidth="md">
        <div className="space-y-4">
          <p className="text-sm text-slate-700">It will be locked, shown to the patient and added to the report. It cannot be edited afterwards.</p>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" size="sm" className="!rounded-md !text-sm" onClick={() => setConfirming(false)}>Cancel</Button>
            <Button type="button" size="sm" className="!rounded-md !text-sm" onClick={() => { setConfirming(false); void run(onFinalize); }}>
              Confirm finalization
            </Button>
          </div>
        </div>
      </Modal>
    </section>
  );
};

const PatientMessage: React.FC<{ text: string }> = ({ text }) => (
  <div className="rounded-md border border-slate-200 p-4">
    <p className="text-sm text-slate-600">Patient&rsquo;s message with the review request</p>
    <p className="whitespace-pre-wrap break-words text-sm text-slate-900">{text}</p>
  </div>
);

export default DentistAssessmentForm;
