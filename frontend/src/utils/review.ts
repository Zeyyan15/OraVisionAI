/**
 * OraVisionAI — Rules shared by the dentist review screens.
 *
 * Colour carries meaning here: red is a high-risk finding or habit, amber is
 * uncertainty or follow-up, green is low concern, and neutral is plain information.
 */

import { PatientLifestyleContext, ProbabilityItem } from '../types/screening';
import { LESION_CLASSES, LesionClassCode } from '../types/domain';

export type Tone = 'red' | 'amber' | 'green' | 'neutral';

/** The top two classes are "close" below this difference in model score. */
export const LOW_SEPARATION = 0.15;

export const TONES: Record<Tone, string> = {
  red: 'border-rose-300 bg-rose-50 text-rose-900',
  amber: 'border-amber-300 bg-amber-50 text-amber-900',
  green: 'border-emerald-300 bg-emerald-50 text-emerald-900',
  neutral: 'border-slate-200 bg-slate-50 text-slate-800',
};

/** One number format for model scores everywhere on the review screens. */
export function formatScore(value: number): string {
  const score = Math.max(0, Math.min(100, value * 100));
  if (score < 0.1) return '<0.1%';
  return score > 99.9 ? '>99.9%' : `${score.toFixed(1)}%`;
}

export function className(item: ProbabilityItem): string {
  return LESION_CLASSES[item.class_code as LesionClassCode] || item.class_name;
}

export function rankScores(probabilities: ProbabilityItem[] | undefined) {
  const ranked = [...(probabilities ?? [])].sort((a, b) => b.probability - a.probability);
  const lowSeparation = ranked.length > 1 && ranked[0].probability - ranked[1].probability < LOW_SEPARATION;
  return { ranked, lowSeparation };
}

const CANCER = ['MC', 'OC'];

export function findingTone(code: string, lowSeparation: boolean): Tone {
  if (CANCER.includes(code)) return 'red';
  // Lichen planus can turn malignant, so it is never shown as low concern.
  if (lowSeparation || code === 'OLP') return 'amber';
  return 'green';
}

export interface RiskHabit {
  label: string;
  tone: Tone;
}

export function riskHabits(lifestyle: PatientLifestyleContext | null | undefined) {
  const betel = lifestyle?.betel_quid_user;
  const smoking = lifestyle?.smoking_status;
  const alcohol = lifestyle?.alcohol_consumption;
  const habits: RiskHabit[] = [
    betel === true ? { label: 'Betel quid: yes', tone: 'red' }
      : betel === false ? { label: 'Betel quid: no', tone: 'green' }
      : { label: 'Betel quid: not reported', tone: 'neutral' },
    smoking
      ? {
          label: `Smoking: ${smoking.replace(/_/g, ' ')}`,
          tone: smoking === 'regular' || smoking === 'heavy' ? 'red' : smoking === 'never' ? 'green' : 'amber',
        }
      : { label: 'Smoking: not reported', tone: 'neutral' },
    alcohol
      ? {
          label: `Alcohol: ${alcohol}`,
          tone: alcohol === 'frequent' ? 'red' : alcohol === 'none' ? 'green' : 'amber',
        }
      : { label: 'Alcohol: not reported', tone: 'neutral' },
  ];
  return { habits, highRisk: habits.some((habit) => habit.tone === 'red') };
}

export function formatMoment(value: string | null | undefined): string {
  if (!value) return '';
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? ''
    : date.toLocaleString(undefined, { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}
