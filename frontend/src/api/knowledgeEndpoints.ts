/**
 * OraVisionAI — Oral Condition Knowledge API Callers
 *
 * Patients receive precautions only. The complete clinical text is returned by the
 * backend to approved dentists only.
 */

import { apiClient } from './client';

export interface PatientPrecautions {
  class_code: string;
  condition_name: string;
  urgent: string | null;
  precautions: string[];
  see_a_dentist: string[];
  emergency: string[];
  general: string[];
}

export interface KnowledgeSection {
  title: string;
  text: string | null;
  groups: { title: string | null; items: string[] }[];
}

export interface TreatmentGroup {
  goal: string;
  rows: { medicine: string; dose: string; duration: string | null }[];
}

export interface ClinicalConditionKnowledge {
  class_code: string;
  condition_name: string;
  source_title: string;
  alerts: string[];
  sections: KnowledgeSection[];
  treatments: TreatmentGroup[];
  treatment_sections: string[];
}

export interface ClinicalKnowledge {
  source: string;
  review_status: string;
  conditions: ClinicalConditionKnowledge[];
}

export interface AISummary {
  class_code: string;
  condition_name: string;
  summary: string;
  provider: string;
  model: string;
  skipped_models: string[];
  unverified_figures: string[];
}

/** Accepts a class code ("MC") or a class name ("Mouth Cancer"). */
export async function getPrecautions(condition: string): Promise<PatientPrecautions> {
  return apiClient.get<PatientPrecautions>(`/api/knowledge/precautions/${encodeURIComponent(condition)}`);
}

export async function getClinicalKnowledge(): Promise<ClinicalKnowledge> {
  return apiClient.get<ClinicalKnowledge>('/api/knowledge/clinical');
}

export async function createAISummary(classCode: string, confidence?: number): Promise<AISummary> {
  return apiClient.post<AISummary>(`/api/knowledge/clinical/${encodeURIComponent(classCode)}/summary`, {
    confidence: confidence ?? null,
  });
}
