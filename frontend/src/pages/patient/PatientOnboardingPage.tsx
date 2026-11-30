/**
 * OraVisionAI — Patient Onboarding
 *
 * Collects a new patient's details one card at a time before the dashboard opens.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import {
  ClipboardCheck, HeartPulse, Leaf, NotebookPen, Phone, Pill, ShieldAlert, Siren, Smile, UserRound,
} from 'lucide-react';
import {
  AlcoholConsumption, Gender, SmokingStatus,
  getMyMedicalProfile, getMyPatientProfile, isPatientProfileComplete,
  saveMyMedicalProfile, updateMyPatientProfile,
} from '../../api/patientEndpoints';
import { Choice, MultiChoice, SingleChoice } from '../../components/patient/ChoiceFields';
import {
  OnboardingCards, OnboardingDone, OnboardingLoadError, OnboardingPage, OnboardingReview,
} from '../../components/onboarding/OnboardingShell';
import { useStepper } from '../../components/onboarding/useStepper';
import { Input } from '../../components/ui/Input';
import { useAuth } from '../../hooks/useAuth';

interface Answers {
  firstName: string;
  lastName: string;
  dateOfBirth: string;
  gender: string;
  phone: string;
  address: string;
  emergencyName: string;
  emergencyPhone: string;
  medicalHistory: string[] | null;
  dentalHistory: string[] | null;
  allergies: string[] | null;
  medications: string[] | null;
  smoking: string;
  alcohol: string;
  betelQuid: string;
  notes: string;
}

type Errors = Partial<Record<keyof Answers, string>>;

const EMPTY: Answers = {
  firstName: '', lastName: '', dateOfBirth: '', gender: '', phone: '', address: '',
  emergencyName: '', emergencyPhone: '', medicalHistory: null, dentalHistory: null,
  allergies: null, medications: null, smoking: '', alcohol: '', betelQuid: '', notes: '',
};

const GENDERS: Choice[] = [
  { value: 'female', label: 'Female' }, { value: 'male', label: 'Male' },
  { value: 'other', label: 'Other' }, { value: 'prefer_not_to_say', label: 'Prefer not to say' },
];
const SMOKING: Choice[] = [
  { value: 'never', label: 'Never' }, { value: 'former', label: 'I used to' },
  { value: 'occasional', label: 'Occasionally' }, { value: 'regular', label: 'Regularly' }, { value: 'heavy', label: 'Heavily' },
];
const ALCOHOL: Choice[] = [
  { value: 'none', label: 'None' }, { value: 'occasional', label: 'Occasionally' },
  { value: 'moderate', label: 'Moderately' }, { value: 'frequent', label: 'Frequently' },
];
const YES_NO: Choice[] = [{ value: 'no', label: 'No' }, { value: 'yes', label: 'Yes' }];

const MEDICAL_OPTIONS = ['Diabetes', 'High blood pressure', 'Heart disease', 'Asthma', 'Thyroid disorder', 'Kidney disease', 'Bleeding disorder', 'Hepatitis', 'HIV', 'Cancer'];
const DENTAL_OPTIONS = ['Fillings', 'Root canal', 'Tooth extraction', 'Gum disease', 'Braces', 'Dentures', 'Dental implants', 'Mouth ulcers', 'Tooth sensitivity'];
const ALLERGY_OPTIONS = ['Penicillin', 'Latex', 'Local anaesthetic', 'Aspirin or NSAIDs', 'Sulfa drugs', 'Food allergy'];

const STEPS = [
  { title: 'About you', icon: UserRound, hint: 'Your basic details.', fields: ['firstName', 'lastName', 'dateOfBirth', 'gender'] },
  { title: 'How to reach you', icon: Phone, hint: 'Your phone number and home address.', fields: ['phone', 'address'] },
  { title: 'Emergency contact', icon: Siren, hint: 'Someone we can note down in case of an emergency.', fields: ['emergencyName', 'emergencyPhone'] },
  { title: 'Medical history', icon: HeartPulse, hint: 'Select every condition you have or have had.', fields: ['medicalHistory'] },
  { title: 'Dental history', icon: Smile, hint: 'Select past treatments and problems.', fields: ['dentalHistory'] },
  { title: 'Allergies', icon: ShieldAlert, hint: 'Include medicines, materials and foods.', fields: ['allergies'] },
  { title: 'Current medications', icon: Pill, hint: 'Add each medicine you take at the moment.', fields: ['medications'] },
  { title: 'Lifestyle', icon: Leaf, hint: 'These habits can affect oral health.', fields: ['smoking', 'alcohol', 'betelQuid'] },
  { title: 'Anything else?', icon: NotebookPen, hint: 'Optional notes for your dental professional.', fields: ['notes'] },
  { title: 'Check your details', icon: ClipboardCheck, hint: 'Make sure everything is correct before you finish.', fields: [] },
] as const;
const REVIEW_STEP = STEPS.length - 1;

function today(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function isPhone(value: string): boolean {
  const digits = value.replace(/\D/g, '').length;
  return /^\+?[\d\s\-()]+$/.test(value.trim()) && digits >= 7 && digits <= 15;
}

function validate(step: number, answers: Answers): Errors {
  const errors: Errors = {};
  for (const field of STEPS[step].fields as readonly (keyof Answers)[]) {
    if (field === 'notes') continue;
    const value = answers[field];
    if (value === null) errors[field] = 'Choose at least one answer, or choose “None”.';
    else if (typeof value === 'string' && !value.trim()) errors[field] = 'This is required.';
  }
  const { dateOfBirth, phone, emergencyPhone } = answers;
  if (step === 0 && dateOfBirth && (dateOfBirth < '1900-01-01' || dateOfBirth >= today())) errors.dateOfBirth = 'Enter a valid date of birth.';
  if (step === 1 && phone.trim() && !isPhone(phone)) errors.phone = 'Enter a valid phone number, with 7 to 15 digits.';
  if (step === 2 && emergencyPhone.trim() && !isPhone(emergencyPhone)) errors.emergencyPhone = 'Enter a valid phone number, with 7 to 15 digits.';
  return errors;
}

const labelFor = (options: Choice[], value: string) => options.find((option) => option.value === value)?.label ?? value;
const listText = (items: string[] | null) => (items?.length ? items.join(', ') : 'None');

function summary(step: number, a: Answers): [string, string][] {
  switch (step) {
    case 0: return [['Name', `${a.firstName} ${a.lastName}`], ['Date of birth', a.dateOfBirth], ['Gender', labelFor(GENDERS, a.gender)]];
    case 1: return [['Phone', a.phone], ['Address', a.address]];
    case 2: return [['Contact name', a.emergencyName], ['Contact phone', a.emergencyPhone]];
    case 3: return [['Conditions', listText(a.medicalHistory)]];
    case 4: return [['Dental history', listText(a.dentalHistory)]];
    case 5: return [['Allergies', listText(a.allergies)]];
    case 6: return [['Medications', listText(a.medications)]];
    case 7: return [['Smoking', labelFor(SMOKING, a.smoking)], ['Alcohol', labelFor(ALCOHOL, a.alcohol)], ['Betel quid, paan or gutka', labelFor(YES_NO, a.betelQuid)]];
    default: return [['Notes', a.notes.trim() || 'None']];
  }
}

export function PatientOnboardingPage() {
  const { logout, refreshProfile } = useAuth();
  const navigate = useNavigate();
  const [status, setStatus] = useState<'loading' | 'ready' | 'complete' | 'done' | 'error'>('loading');
  const [answers, setAnswers] = useState<Answers>(EMPTY);
  const [hasMedicalProfile, setHasMedicalProfile] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const stepper = useStepper(status === 'ready', () => {
    setErrors({});
    setSaveError(null);
  });
  const { step, returnToReview, setReturnToReview, goTo, shake } = stepper;

  const load = useCallback(async () => {
    setStatus('loading');
    try {
      const profile = await getMyPatientProfile();
      if (isPatientProfileComplete(profile)) {
        setStatus('complete');
        return;
      }
      const medical = profile.has_medical_profile ? await getMyMedicalProfile() : null;
      setHasMedicalProfile(Boolean(medical));
      setAnswers({
        ...EMPTY,
        // "User" is the server's placeholder for an unknown name.
        firstName: profile.first_name === 'User' ? '' : profile.first_name,
        lastName: profile.last_name === 'User' ? '' : profile.last_name,
        dateOfBirth: profile.date_of_birth ?? '',
        gender: profile.gender ?? '',
        phone: profile.phone_number ?? '',
        address: profile.address ?? '',
        emergencyName: profile.emergency_contact_name ?? '',
        emergencyPhone: profile.emergency_contact_phone ?? '',
        ...(medical && {
          medicalHistory: medical.medical_history,
          dentalHistory: medical.dental_history,
          allergies: medical.allergies,
          medications: medical.current_medications,
          smoking: medical.smoking_status,
          alcohol: medical.alcohol_consumption,
          betelQuid: medical.betel_quid_user ? 'yes' : 'no',
          notes: medical.additional_notes ?? '',
        }),
      });
      setStatus('ready');
    } catch (error) {
      console.error('Failed to load patient profile:', error);
      setStatus('error');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const set = <K extends keyof Answers>(field: K, value: Answers[K]) => {
    setAnswers((previous) => ({ ...previous, [field]: value }));
    setErrors((previous) => ({ ...previous, [field]: undefined }));
  };

  // Let the success screen show for a moment, then open the dashboard.
  useEffect(() => {
    if (status !== 'done') return;
    const timer = window.setTimeout(() => navigate('/patient/dashboard', { replace: true }), 1800);
    return () => window.clearTimeout(timer);
  }, [status, navigate]);

  const finish = async () => {
    // Re-check every card, in case an answer was changed after it was first validated.
    for (let index = 0; index < REVIEW_STEP; index += 1) {
      const found = validate(index, answers);
      if (Object.keys(found).length) {
        goTo(index);
        setErrors(found);
        setReturnToReview(true);
        return;
      }
    }
    setSaving(true);
    setSaveError(null);
    try {
      await updateMyPatientProfile({
        first_name: answers.firstName.trim(),
        last_name: answers.lastName.trim(),
        date_of_birth: answers.dateOfBirth,
        gender: answers.gender as Gender,
        phone_number: answers.phone.trim(),
        address: answers.address.trim(),
        emergency_contact_name: answers.emergencyName.trim(),
        emergency_contact_phone: answers.emergencyPhone.trim(),
      });
      await saveMyMedicalProfile({
        medical_history: answers.medicalHistory ?? [],
        dental_history: answers.dentalHistory ?? [],
        allergies: answers.allergies ?? [],
        current_medications: answers.medications ?? [],
        smoking_status: answers.smoking as SmokingStatus,
        alcohol_consumption: answers.alcohol as AlcoholConsumption,
        betel_quid_user: answers.betelQuid === 'yes',
        additional_notes: answers.notes.trim(),
      }, hasMedicalProfile);
      await refreshProfile();
      setStatus('done');
    } catch (error) {
      console.error('Failed to save patient profile:', error);
      setSaveError('We could not save your details. Your answers are still here, so please try again.');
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

  if (status === 'complete') return <Navigate to="/patient/dashboard" replace />;

  const text = (field: 'firstName' | 'lastName' | 'phone' | 'emergencyName' | 'emergencyPhone' | 'dateOfBirth') => ({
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
      <Input label="Date of birth" type="date" min="1900-01-01" max={today()} autoComplete="bday" {...text('dateOfBirth')} />
      <SingleChoice legend="Gender" name="gender" options={GENDERS} value={answers.gender} onChange={(value) => set('gender', value)} error={errors.gender} />
    </>,
    <>
      <Input label="Phone number" type="tel" maxLength={30} placeholder="+92 300 1234567" autoComplete="tel" {...text('phone')} />
      <div className="ob-textarea">
        <label htmlFor="onboarding-address">Home address</label>
        <textarea id="onboarding-address" rows={4} maxLength={500} autoComplete="street-address" aria-invalid={Boolean(errors.address)} value={answers.address} onChange={(event) => set('address', event.target.value)} />
        {errors.address && <p className="ob-error" role="alert">{errors.address}</p>}
      </div>
    </>,
    <>
      <Input label="Contact's full name" maxLength={150} {...text('emergencyName')} />
      <Input label="Contact's phone number" type="tel" maxLength={30} placeholder="+92 300 1234567" {...text('emergencyPhone')} />
    </>,
    <MultiChoice key="medical" legend="Medical conditions" name="medical" options={MEDICAL_OPTIONS} noneLabel="None" addLabel="Add another condition" value={answers.medicalHistory} onChange={(value) => set('medicalHistory', value)} error={errors.medicalHistory} />,
    <MultiChoice key="dental" legend="Dental treatments and problems" name="dental" options={DENTAL_OPTIONS} noneLabel="None" addLabel="Add another" value={answers.dentalHistory} onChange={(value) => set('dentalHistory', value)} error={errors.dentalHistory} />,
    <MultiChoice key="allergies" legend="Allergies" name="allergies" options={ALLERGY_OPTIONS} noneLabel="No known allergies" addLabel="Add another allergy" value={answers.allergies} onChange={(value) => set('allergies', value)} error={errors.allergies} />,
    <MultiChoice key="medications" legend="Medicines you take now" name="medications" options={[]} noneLabel="I take no medicines" addLabel="Type a medicine name, then press Add" value={answers.medications} onChange={(value) => set('medications', value)} error={errors.medications} />,
    <>
      <SingleChoice legend="Do you smoke?" name="smoking" options={SMOKING} value={answers.smoking} onChange={(value) => set('smoking', value)} error={errors.smoking} />
      <SingleChoice legend="Do you drink alcohol?" name="alcohol" options={ALCOHOL} value={answers.alcohol} onChange={(value) => set('alcohol', value)} error={errors.alcohol} />
      <SingleChoice legend="Do you chew betel quid, paan or gutka?" name="betel" options={YES_NO} value={answers.betelQuid} onChange={(value) => set('betelQuid', value)} error={errors.betelQuid} />
    </>,
    <div className="ob-textarea">
      <label htmlFor="onboarding-notes">Additional notes (optional)</label>
      <textarea id="onboarding-notes" rows={7} maxLength={2000} value={answers.notes} onChange={(event) => set('notes', event.target.value)} />
    </div>,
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
          title={`You're all set, ${answers.firstName.trim()}!`}
          text="Your details are saved. Opening your dashboard…"
          onOpen={() => navigate('/patient/dashboard', { replace: true })}
        />
      )}
      {status === 'ready' && (
        <OnboardingCards
          steps={STEPS}
          stepper={stepper}
          greeting={step > 0 && answers.firstName.trim() ? `Nice to meet you, ${answers.firstName.trim()}` : 'Let’s set up your profile'}
          label="Profile setup"
          submitLabel="Finish and open dashboard"
          saving={saving}
          saveError={saveError}
          onSubmit={handleSubmit}
        >
          {cards[step]}
        </OnboardingCards>
      )}
    </OnboardingPage>
  );
}

export default PatientOnboardingPage;
