/**
 * OraVisionAI — Sticky case header: patient, status, actions, and a row of case facts.
 * Colour is used on the text of a value only when it carries meaning.
 */

import React, { useEffect, useRef } from 'react';
import { ArrowLeft, FileDown, MessageSquare, Video } from 'lucide-react';
import { ScreeningReviewResponse } from '../../types/screening';
import { DentistAssessment } from '../../types/dentist';
import { Button } from '../ui/Button';
import { className, findingTone, formatMoment, formatScore, rankScores, riskHabits, Tone } from '../../utils/review';

interface Props {
  review: ScreeningReviewResponse;
  assessment: DentistAssessment | null;
  messaging: boolean;
  downloading: boolean;
  onBack: () => void;
  onMessage: () => void;
  onDownload: () => void;
  onConsultation: (consultationId: string) => void;
  /** Reports the bar's height so the columns below can stick just under it. */
  onHeight: (height: number) => void;
}

const INK: Record<Tone, string> = { red: 'text-rose-700', amber: 'text-amber-700', green: 'text-emerald-700', neutral: 'text-slate-900' };
const TRIAGE: Record<string, Tone> = { low: 'green', moderate: 'amber', high: 'red', critical: 'red' };
const BUTTON = '!rounded-md !text-sm !font-semibold';
const SECONDARY = `${BUTTON} !border-slate-300 !bg-white`;

const sentence = (value: string) => value.charAt(0).toUpperCase() + value.slice(1);

function status(review: ScreeningReviewResponse, assessment: DentistAssessment | null): { label: string; tone: Tone } {
  if (review.screening_status !== 'completed') return { label: `Analysis ${review.screening_status}`, tone: 'amber' };
  if (assessment?.is_finalized) {
    const written = assessment.clinical_observations || assessment.diagnosis_notes || assessment.treatment_recommendation;
    return written ? { label: 'Reviewed and finalized', tone: 'neutral' } : { label: 'Locked without notes', tone: 'amber' };
  }
  return assessment?.clinical_observations || assessment?.diagnosis_notes
    ? { label: 'Draft saved', tone: 'neutral' }
    : { label: 'Awaiting your review', tone: 'amber' };
}

const Fact: React.FC<{ label: string; children: React.ReactNode }> = ({ label, children }) => (
  <div className="min-w-0 px-4 py-2">
    <dt className="text-sm text-slate-500">{label}</dt>
    <dd className="text-sm font-semibold">{children}</dd>
  </div>
);

export const ReviewSummaryBar: React.FC<Props> = ({ review, assessment, messaging, downloading, onBack, onMessage, onDownload, onConsultation, onHeight }) => {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const observer = new ResizeObserver(() => onHeight(element.offsetHeight));
    observer.observe(element);
    return () => observer.disconnect();
  }, [onHeight]);

  const { habits, highRisk } = riskHabits(review.patient_lifestyle);
  const { ranked, lowSeparation } = rankScores(review.primary_prediction?.probabilities);
  const state = status(review, assessment);
  const triage = review.risk_assessment?.risk_level;
  const appointment = review.linked_appointment;
  const demographics = [
    review.patient_age != null ? `${review.patient_age} years` : 'Age not given',
    review.patient_gender ? sentence(review.patient_gender.replace(/_/g, ' ')) : 'Sex not given',
  ].join(', ');

  return (
    <div ref={ref} className="z-10 overflow-hidden rounded-lg border border-slate-300 bg-white lg:sticky lg:top-16" aria-label="Case summary">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-slate-200 px-4 py-2">
        <button type="button" onClick={onBack} aria-label="Back to cases" title="Back to cases" className="-ml-2 rounded-md p-2 text-slate-600 hover:bg-slate-100">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        </button>
        <h1 className="text-xl font-semibold text-slate-900">{review.patient_name || 'Patient'}</h1>
        <span className="text-sm text-slate-600">{demographics}</span>
        <span className={`border-l border-slate-300 pl-4 text-sm font-semibold ${INK[state.tone]}`} data-testid="case-status">{state.label}</span>
        <div className="ml-auto flex flex-wrap gap-2">
          {appointment?.consultation_id && (
            <Button type="button" variant="outline" size="sm" className={SECONDARY} onClick={() => onConsultation(appointment.consultation_id!)}>
              <Video className="h-4 w-4" aria-hidden="true" />Consultation
            </Button>
          )}
          {review.patient_id && (
            <Button type="button" variant="outline" size="sm" className={SECONDARY} onClick={onMessage} loading={messaging}>
              <MessageSquare className="h-4 w-4" aria-hidden="true" />Message patient
            </Button>
          )}
          {assessment?.is_finalized && review.screening_status === 'completed' && (
            <Button type="button" size="sm" className={BUTTON} onClick={onDownload} loading={downloading}>
              <FileDown className="h-4 w-4" aria-hidden="true" />Download PDF
            </Button>
          )}
        </div>
      </div>

      <div className="flex flex-col lg:flex-row">
        <dl className="grid grid-cols-2 sm:flex sm:flex-wrap sm:divide-x sm:divide-slate-200" aria-label="Risk habits">
          {habits.map((habit) => {
            const [label, value] = habit.label.split(': ');
            return (
              <Fact key={label} label={label}>
                <span data-tone={habit.tone} className={INK[habit.tone]}>{sentence(value)}</span>
              </Fact>
            );
          })}
          {triage && (
            <Fact label="Triage">
              <span data-tone={TRIAGE[triage] || 'neutral'} className={INK[TRIAGE[triage] || 'neutral']}>{sentence(triage)}</span>
            </Fact>
          )}
          {appointment && (
            <Fact label="Appointment">
              <span className="text-slate-900">{formatMoment(appointment.scheduled_start)}, {appointment.status}</span>
            </Fact>
          )}
        </dl>

        {ranked.length > 0 && (
          <div className={`border-t border-slate-200 px-4 py-2 lg:ml-auto lg:border-l lg:border-t-0 ${lowSeparation ? 'bg-amber-50' : ''}`} aria-label="AI result">
            <p className={`text-sm ${lowSeparation ? 'font-semibold text-amber-800' : 'text-slate-500'}`}>
              {lowSeparation ? 'Low separation, top 2 close' : 'AI result'}
            </p>
            <ol className="flex flex-wrap gap-x-4">
              {ranked.slice(0, 2).map((item, index) => {
                const tone = index === 0 || lowSeparation ? findingTone(item.class_code, lowSeparation) : 'neutral';
                return (
                  <li key={item.class_code} data-tone={tone} className={`text-sm ${index === 0 || lowSeparation ? 'font-semibold' : ''} ${INK[tone]}`}>
                    {className(item)} <span className="tabular-nums">{formatScore(item.probability)}</span>
                  </li>
                );
              })}
            </ol>
          </div>
        )}
      </div>

      {highRisk && (
        <p role="alert" className="border-l-4 border-t border-l-rose-600 border-t-slate-200 bg-rose-50 px-4 py-2 text-sm font-semibold text-rose-800">
          High-risk habits: consider biopsy regardless of AI score.
        </p>
      )}
    </div>
  );
};
