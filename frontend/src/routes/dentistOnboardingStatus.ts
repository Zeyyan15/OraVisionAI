import { DentistProfile, DentistVerification } from '../types/dentist';

/** A dentist fills the cards until a request is waiting for review, and again after a rejection. */
export function needsDentistOnboarding(profile: DentistProfile, verification: DentistVerification | null): boolean {
  if (profile.verification_status === 'approved') return false;
  if (!verification) return profile.verification_status !== 'suspended' as DentistProfile['verification_status'];
  return verification.status === 'rejected';
}
