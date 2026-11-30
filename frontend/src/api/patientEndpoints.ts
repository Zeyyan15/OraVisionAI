/**
 * OraVisionAI — Patient Profile Endpoints
 */

import { apiClient } from './client';
import { ApiError } from './errors';

const PATIENT_ME = '/api/patients/me';
const MEDICAL_PROFILE = '/api/patients/me/medical-profile';

export type Gender = 'male' | 'female' | 'other' | 'prefer_not_to_say';
export type SmokingStatus = 'never' | 'former' | 'occasional' | 'regular' | 'heavy';
export type AlcoholConsumption = 'none' | 'occasional' | 'moderate' | 'frequent';

export interface PatientDetails {
  first_name: string;
  last_name: string;
  phone_number: string | null;
  date_of_birth: string | null;
  gender: Gender | null;
  address: string | null;
  emergency_contact_name: string | null;
  emergency_contact_phone: string | null;
}

export interface PatientProfile extends PatientDetails {
  has_medical_profile: boolean;
}

export interface MedicalProfile {
  medical_history: string[];
  dental_history: string[];
  allergies: string[];
  current_medications: string[];
  smoking_status: SmokingStatus;
  alcohol_consumption: AlcoholConsumption;
  betel_quid_user: boolean;
  additional_notes: string | null;
}

/** A patient reaches the dashboard only once every required detail is saved. */
export function isPatientProfileComplete(profile: PatientProfile): boolean {
  return Boolean(
    profile.first_name &&
      profile.last_name &&
      profile.date_of_birth &&
      profile.gender &&
      profile.phone_number &&
      profile.address &&
      profile.emergency_contact_name &&
      profile.emergency_contact_phone &&
      profile.has_medical_profile,
  );
}

export const getMyPatientProfile = () => apiClient.get<PatientProfile>(PATIENT_ME);

export const updateMyPatientProfile = (details: PatientDetails) =>
  apiClient.patch<PatientProfile>(PATIENT_ME, details);

export const getMyMedicalProfile = () => apiClient.get<MedicalProfile>(MEDICAL_PROFILE);

export async function saveMyMedicalProfile(profile: MedicalProfile, exists: boolean): Promise<MedicalProfile> {
  if (!exists) {
    try {
      return await apiClient.post<MedicalProfile>(MEDICAL_PROFILE, profile);
    } catch (error) {
      // 409: an earlier attempt already created it, so update it instead.
      if (!(error instanceof ApiError) || error.statusCode !== 409) throw error;
    }
  }
  return apiClient.patch<MedicalProfile>(MEDICAL_PROFILE, profile);
}
