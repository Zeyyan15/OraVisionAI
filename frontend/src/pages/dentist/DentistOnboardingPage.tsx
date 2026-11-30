/**
 * OraVisionAI — Dentist Onboarding
 *
 * Collects a new dentist's details and credential document one card at a time, then
 * submits them for administrator approval.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { BadgeCheck, Building2, ClipboardCheck, FileText, NotebookPen, UserRound } from 'lucide-react';
import {
  getMyDentistProfile, getMyVerificationStatus, submitMyVerification, updateMyDentistProfile, uploadMyVerificationDocument,
} from '../../api/dentistEndpoints';
import { ApiError } from '../../api/errors';
import { DocumentPicker } from '../../components/dentist/DocumentPicker';
import {
  OnboardingCards, OnboardingDone, OnboardingLoadError, OnboardingPage, OnboardingReview,
} from '../../components/onboarding/OnboardingShell';
import { useStepper } from '../../components/onboarding/useStepper';
import { Choice, SingleChoice } from '../../components/patient/ChoiceFields';
import { Alert } from '../../components/ui/Alert';
import { Input } from '../../components/ui/Input';
import { useAuth } from '../../hooks/useAuth';
import { needsDentistOnboarding } from '../../routes/dentistOnboardingStatus';
import { DOCUMENT_TYPES, isWebLink } from '../../utils/credentialDocument';

interface Answers {
  firstName: string;
  lastName: string;
  phone: string;
  licence: string;
  specialization: string;
  otherSpecialization: string;
  experience: string;
  clinicName: string;
  clinicAddress: string;
  bio: string;
  documentType: string;
  file: File | null;
  link: string;
}

type Errors = Partial<Record<keyof Answers, string>>;

const EMPTY: Answers = {
  firstName: '', lastName: '', phone: '', licence: '', specialization: '', otherSpecialization: '', experience: '',
  clinicName: '', clinicAddress: '', bio: '', documentType: '', file: null, link: '',
};

const SPECIALIZATIONS = [
  'General Dentistry', 'Oral Medicine', 'Oral and Maxillofacial Surgery', 'Periodontics', 'Orthodontics',
  'Endodontics', 'Prosthodontics', 'Pediatric Dentistry',
];
const asChoices = (values: string[]): Choice[] => values.map((value) => ({ value, label: value }));
const SPECIALIZATION_CHOICES = asChoices([...SPECIALIZATIONS, 'Other']);
const DOCUMENT_CHOICES = asChoices(DOCUMENT_TYPES);

const STEPS = [
  { title: 'About you', icon: UserRound, hint: 'Your name and contact number.' },
  { title: 'Your licence', icon: BadgeCheck, hint: 'The details the administrator will verify.' },
  { title: 'Your practice', icon: Building2, hint: 'Where patients can find you.' },
  { title: 'About your work', icon: NotebookPen, hint: 'Optional. Patients see this on your profile.' },
  { title: 'Proof of registration', icon: FileText, hint: 'Attach your licence or certificate.' },
  { title: 'Check your details', icon: ClipboardCheck, hint: 'Make sure everything is correct before you send it.' },
] as const;
const REVIEW_STEP = STEPS.length - 1;

const specializationOf = (a: Answers) => (a.specialization === 'Other' ? a.otherSpecialization.trim() : a.specialization);

function validate(step: number, a: Answers): Errors {
  const errors: Errors = {};
  const required = (field: keyof Answers) => {
    const value = a[field];
    if (typeof value === 'string' && !value.trim()) errors[field] = 'This is required.';
  };
  if (step === 0) {
    (['firstName', 'lastName', 'phone'] as const).forEach(required);
    const digits = a.phone.replace(/\D/g, '').length;
    if (a.phone.trim() && (!/^\+?[\d\s\-()]+$/.test(a.phone.trim()) || digits < 7 || digits > 15)) {
      errors.phone = 'Enter a valid phone number, with 7 to 15 digits.';
    }
  }
  if (step === 1) {
    (['licence', 'specialization', 'experience'] as const).forEach(required);
    if (a.specialization === 'Other') required('otherSpecialization');
    if (a.licence.trim() && !/^[A-Za-z0-9][A-Za-z0-9 ./-]{2,49}$/.test(a.licence.trim())) {
      errors.licence = 'Use 3 to 50 letters, digits, spaces, dots, slashes or dashes.';
    }
    if (a.experience.trim() && !(/^\d{1,2}$/.test(a.experience.trim()) && Number(a.experience) <= 70)) {
      errors.experience = 'Enter whole years, from 0 to 70.';
    }
  }
  if (step === 2) (['clinicName', 'clinicAddress'] as const).forEach(required);
  if (step === 4) {
    required('documentType');
    if (!a.file && !a.link.trim()) errors.file = 'Attach a document, or paste a verification link below.';
    if (!a.file && a.link.trim() && !isWebLink(a.link)) errors.link = 'Enter a web address starting with https://';
  }
  return errors;
}

function summary(step: number, a: Answers): [string, string][] {
  switch (step) {
    case 0: return [['Name', `${a.firstName} ${a.lastName}`], ['Phone', a.phone]];
    case 1: return [['Licence number', a.licence], ['Specialization', specializationOf(a)], ['Years of experience', a.experience]];
    case 2: return [['Clinic', a.clinicName], ['Address', a.clinicAddress]];
    case 3: return [['About', a.bio.trim() || 'None']];
    default: return [['Document type', a.documentType], a.file ? ['Attached file', a.file.name] : ['Verification link', a.link.trim()]];
  }
}

export function DentistOnboardingPage() {
  const { logout, refreshProfile } = useAuth();
  const navigate = useNavigate();
  const [status, setStatus] = useState<'loading' | 'ready' | 'complete' | 'done' | 'error'>('loading');
  const [answers, setAnswers] = useState<Answers>(EMPTY);
  const [errors, setErrors] = useState<Errors>({});
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [rejection, setRejection] = useState<string | null>(null);
  const stepper = useStepper(status === 'ready', () => {
    setErrors({});
    setSaveError(null);
  });
  const { step, returnToReview, setReturnToReview, goTo, shake } = stepper;

  const load = useCallback(async () => {
    setStatus('loading');
    try {
      const profile = await getMyDentistProfile();
      const verification = await getMyVerificationStatus().catch((error: unknown) => {
        if (error instanceof ApiError && error.statusCode === 404) return null;
        throw error;
      });
      if (!needsDentistOnboarding(profile, verification)) {
        setStatus('complete');
        return;
      }
      if (profile.verification_status === 'rejected') {
        setRejection(profile.rejection_reason || 'No reason was given.');
      }
      const licence = profile.license_number.startsWith('PENDING-') ? '' : profile.license_number;
      const known = SPECIALIZATIONS.includes(profile.specialization);
      // A brand new account carries default values, which the dentist should confirm.
      setAnswers({
        ...EMPTY,
        firstName: profile.first_name === 'User' ? '' : profile.first_name,
        lastName: profile.last_name === 'User' ? '' : profile.last_name,
        phone: profile.phone_number ?? '',
        licence,
        specialization: licence ? (known ? profile.specialization : 'Other') : '',
        otherSpecialization: licence && !known ? profile.specialization : '',
        experience: licence ? String(profile.years_of_experience) : '',
        clinicName: profile.clinic_name ?? '',
        clinicAddress: profile.clinic_address ?? '',
        bio: profile.bio ?? '',
      });
      setStatus('ready');
    } catch (error) {
      console.error('Failed to load dentist profile:', error);
      setStatus('error');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (status !== 'done') return;
    const timer = window.setTimeout(() => navigate('/dentist/dashboard', { replace: true }), 3200);
    return () => window.clearTimeout(timer);
  }, [status, navigate]);

  const set = <K extends keyof Answers>(field: K, value: Answers[K]) => {
    setAnswers((previous) => ({ ...previous, [field]: value }));
    setErrors((previous) => ({ ...previous, [field]: undefined }));
  };

  const returnWith = (target: number, found: Errors) => {
    goTo(target);
    setErrors(found);
    setReturnToReview(true);
  };

  const finish = async () => {
    for (let index = 0; index < REVIEW_STEP; index += 1) {
      const found = validate(index, answers);
      if (Object.keys(found).length) {
        returnWith(index, found);
        return;
      }
    }
    setSaving(true);
    setSaveError(null);
    try {
      await updateMyDentistProfile({
        first_name: answers.firstName.trim(),
        last_name: answers.lastName.trim(),
        phone_number: answers.phone.trim(),
        license_number: answers.licence.trim(),
        specialization: specializationOf(answers),
        years_of_experience: Number(answers.experience),
        clinic_name: answers.clinicName.trim(),
        clinic_address: answers.clinicAddress.trim(),
        bio: answers.bio.trim(),
      });
    } catch (error) {
      console.error('Failed to save dentist profile:', error);
      setSaving(false);
      if (error instanceof ApiError && error.statusCode === 409) {
        returnWith(1, { licence: error.message });
      } else {
        setSaveError('We could not save your details. Your answers are still here, so please try again.');
      }
      return;
    }
    try {
      if (answers.file) {
        await uploadMyVerificationDocument(answers.documentType, answers.file);
      } else {
        const link = answers.link.trim();
        await submitMyVerification({ document_type: answers.documentType, document_url: link, file_name: answers.documentType });
      }
      await refreshProfile();
      setStatus('done');
    } catch (error) {
      console.error('Failed to submit verification:', error);
      const reason = error instanceof ApiError && error.statusCode < 500 ? ` ${error.message}` : ' Please try again.';
      setSaveError(`Your details are saved, but the request was not sent.${reason}`);
      setSaving(false);
    }
  };

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    if (saving) return;
    if (step === REVIEW_STEP) {
      void finish();
      return;
    }
    const found = validate(step, answers);
    if (Object.keys(found).length) {
      setErrors(found);
      shake();
      return;
    }
    goTo(returnToReview ? REVIEW_STEP : step + 1);
  };

  const signOut = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  if (status === 'complete') return <Navigate to="/dentist/dashboard" replace />;

  const text = (field: 'firstName' | 'lastName' | 'phone' | 'licence' | 'otherSpecialization' | 'experience' | 'clinicName' | 'link') => ({
    id: `onboarding-${field}`,
    value: answers[field],
    error: errors[field],
    onChange: (event: React.ChangeEvent<HTMLInputElement>) => set(field, event.target.value),
  });

  const cards = [
    <>
      <div className="ob-row">
        <Input label="First name" maxLength={100} autoComplete="given-name" {...text('firstName')} />
        <Input label="Last name" maxLength={100} autoComplete="family-name" {...text('lastName')} />
      </div>
      <Input label="Phone number" type="tel" maxLength={30} placeholder="+92 300 1234567" autoComplete="tel" {...text('phone')} />
    </>,
    <>
      <Input label="Dental licence or registration number" maxLength={50} {...text('licence')} />
      <SingleChoice legend="Specialization" name="specialization" options={SPECIALIZATION_CHOICES} value={answers.specialization} onChange={(value) => set('specialization', value)} error={errors.specialization} />
      {answers.specialization === 'Other' && <Input label="Your specialization" maxLength={150} {...text('otherSpecialization')} />}
      <Input label="Years of clinical experience" inputMode="numeric" maxLength={2} {...text('experience')} />
    </>,
    <>
      <Input label="Clinic or practice name" maxLength={200} autoComplete="organization" {...text('clinicName')} />
      <div className="ob-textarea">
        <label htmlFor="onboarding-clinicAddress">Clinic address</label>
        <textarea id="onboarding-clinicAddress" rows={4} maxLength={500} autoComplete="street-address" aria-invalid={Boolean(errors.clinicAddress)} value={answers.clinicAddress} onChange={(event) => set('clinicAddress', event.target.value)} />
        {errors.clinicAddress && <p className="ob-error" role="alert">{errors.clinicAddress}</p>}
      </div>
    </>,
    <div className="ob-textarea">
      <label htmlFor="onboarding-bio">Professional biography (optional)</label>
      <textarea id="onboarding-bio" rows={7} maxLength={2000} value={answers.bio} onChange={(event) => set('bio', event.target.value)} />
    </div>,
    <>
      <SingleChoice legend="What are you attaching?" name="documentType" options={DOCUMENT_CHOICES} value={answers.documentType} onChange={(value) => set('documentType', value)} error={errors.documentType} />
      <DocumentPicker file={answers.file} onChange={(file) => set('file', file)} error={errors.file} />
      {!answers.file && <Input label="Or paste a verification link" type="url" maxLength={500} placeholder="https://" {...text('link')} />}
    </>,
    <OnboardingReview
      sections={STEPS.slice(0, REVIEW_STEP).map(({ title }, index) => ({ title, rows: summary(index, answers) }))}
      disabled={saving}
      onEdit={(index) => { setReturnToReview(true); goTo(index); }}
    />,
  ];

  return (
    <OnboardingPage onSignOut={() => void signOut()} busy={saving}>
      {status === 'loading' && <p role="status">Loading your profile…</p>}
      {status === 'error' && (
        <OnboardingLoadError message="We could not load your profile. Please check your connection and try again." onRetry={() => void load()} />
      )}
      {status === 'done' && (
        <OnboardingDone
          title={`Sent for approval, Dr. ${answers.lastName.trim()}!`}
          text="An administrator will check your document. Patients can find you once you are approved."
          onOpen={() => navigate('/dentist/dashboard', { replace: true })}
        />
      )}
      {status === 'ready' && (
        <OnboardingCards
          steps={STEPS}
          stepper={stepper}
          greeting={step > 0 && answers.lastName.trim() ? `Nice to meet you, Dr. ${answers.lastName.trim()}` : 'Let’s verify your practice'}
          label="Dentist setup"
          submitLabel="Submit for approval"
          saving={saving}
          saveError={saveError}
          notice={rejection && step === 0 ? (
            <Alert variant="danger" title="Your last request was not approved">{rejection}</Alert>
          ) : undefined}
          onSubmit={handleSubmit}
        >
          {cards[step]}
        </OnboardingCards>
      )}
    </OnboardingPage>
  );
}

export default DentistOnboardingPage;
