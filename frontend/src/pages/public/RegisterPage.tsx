/**
 * OraVisionAI — Registration Page
 *
 * Registration Role Invariant:
 * Only 'patient' or 'dentist' roles are selectable.
 * 'admin' is strictly forbidden and never exposed.
 * Email ownership is verified via a 6-digit OTP before account creation.
 */

import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Stethoscope, User as UserIcon, Check, Circle, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { AuthLayout } from '../../components/layout/AuthLayout';
import { Input } from '../../components/ui/Input';
import { PasswordInput } from '../../components/ui/PasswordInput';
import { Button } from '../../components/ui/Button';
import { Alert } from '../../components/ui/Alert';
import { AuthErrorDialog } from '../../components/ui/AuthErrorDialog';
import { formatAuthError, FriendlyAuthError } from '../../utils/authErrors';
import { getPasswordRequirements } from '../../utils/password';

export const RegisterPage: React.FC = () => {
  const { sendRegistrationOtp, completeRegistrationWithOtp } = useAuth();
  const navigate = useNavigate();

  const [step, setStep] = useState<'details' | 'otp'>('details');
  const [role, setRole] = useState<'patient' | 'dentist'>('patient');
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [confirmPasswordTouched, setConfirmPasswordTouched] = useState(false);
  const [otp, setOtp] = useState('');
  const [resendCooldown, setResendCooldown] = useState(0);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [authError, setAuthError] = useState<FriendlyAuthError | null>(null);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = window.setTimeout(() => setResendCooldown((prev) => Math.max(0, prev - 1)), 1000);
    return () => window.clearTimeout(timer);
  }, [resendCooldown]);

  const passwordRequirements = getPasswordRequirements(password);
  const isPasswordValid = passwordRequirements.every((r) => r.met);
  const passwordsMatch = password.length > 0 && confirmPassword.length > 0 && password === confirmPassword;
  const confirmPasswordError =
    confirmPasswordTouched && confirmPassword.length > 0 && password !== confirmPassword
      ? 'Passwords do not match.'
      : undefined;

  const handleDetailsSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    setAuthError(null);
    setInfoMessage(null);
    setConfirmPasswordTouched(true);

    if (!firstName.trim() || !lastName.trim() || !email.trim()) {
      setAuthError({
        title: 'Missing required details',
        message: 'Please fill in your first name, last name, and email address.',
      });
      return;
    }

    if (!isPasswordValid) {
      setAuthError({
        title: 'Password requirements not met',
        message: 'Your password must satisfy all four security requirements before continuing.',
      });
      return;
    }

    if (password !== confirmPassword) {
      setAuthError({
        title: 'Passwords do not match',
        message: 'Please make sure your password and confirm password entries match.',
      });
      return;
    }

    setLoading(true);
    try {
      const res = await sendRegistrationOtp(email, firstName, lastName);
      setOtp('');
      setResendCooldown(res.resend_cooldown_seconds || 45);
      setInfoMessage(`We sent a 6-digit verification code to ${res.email}.`);
      setStep('otp');
    } catch (err: any) {
      setAuthError(formatAuthError(err, 'Could not send verification code. Please try again.'));
    } finally {
      setLoading(false);
    }
  };

  const handleOtpSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    setAuthError(null);

    if (!/^\d{6}$/.test(otp.trim())) {
      setAuthError({
        title: 'Invalid verification code',
        message: 'Please enter the 6-digit verification code sent to your email.',
      });
      return;
    }

    setLoading(true);
    try {
      const profile = await completeRegistrationWithOtp(email, otp, password, role, firstName, lastName);
      if (profile.role === 'dentist') {
        navigate('/dentist/dashboard', { replace: true });
      } else {
        navigate('/patient/dashboard', { replace: true });
      }
    } catch (err: any) {
      setAuthError(formatAuthError(err, 'Verification failed. Please check the code and try again.'));
    } finally {
      setLoading(false);
    }
  };

  const handleResendOtp = async () => {
    if (loading || resendCooldown > 0) return;
    setAuthError(null);
    setInfoMessage(null);
    setLoading(true);
    try {
      const res = await sendRegistrationOtp(email, firstName, lastName);
      setResendCooldown(res.resend_cooldown_seconds || 45);
      setInfoMessage(`A new 6-digit code was sent to ${res.email}.`);
    } catch (err: any) {
      setAuthError(formatAuthError(err, 'Could not resend verification code. Please try again.'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout>
          <AuthErrorDialog error={authError} onClose={() => setAuthError(null)} />
          <div className="auth-form-heading">
            <h1>{step === 'details' ? 'Create your account' : 'Verify your email'}</h1>
            <p>
              {step === 'details'
                ? 'Please fill in your details to get started.'
                : `Enter the 6-digit code sent to ${email.trim()}.`}
            </p>
          </div>
          {infoMessage && !authError && (
            <Alert variant="info" className="auth-alert" onClose={() => setInfoMessage(null)}>
              {infoMessage}
            </Alert>
          )}

          {step === 'details' ? (
          <form onSubmit={handleDetailsSubmit} className="auth-form auth-register-form" aria-busy={loading}>
          <fieldset className="auth-role-fieldset" disabled={loading}>
            <legend className="sr-only">I'm joining as a</legend>
            <div className="auth-role-options">
              {(['patient', 'dentist'] as const).map((option) => {
                const Icon = option === 'patient' ? UserIcon : Stethoscope;
                return (
                  <label key={option} className={`auth-role-option${role === option ? ' is-selected' : ''}`}>
                    <input type="radio" name="account-type" value={option} checked={role === option} onChange={() => setRole(option)} />
                    <Icon size={16} strokeWidth={1.75} aria-hidden="true" />
                    <span>{option === 'patient' ? 'Patient' : 'Dentist'}</span>
                  </label>
                );
              })}
            </div>
            {role === 'dentist' && (
              <p className="auth-verification-note"><ShieldCheck size={14} /> License verification is required before consultations are enabled.</p>
            )}
          </fieldset>
            <div className="auth-field-row">
              <Input
                label="First Name"
                required
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                placeholder="Jane"
                autoComplete="given-name"
                disabled={loading}
              />
              <Input
                label="Last Name"
                required
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                placeholder="Doe"
                autoComplete="family-name"
                disabled={loading}
              />
            </div>

            <Input
              label="Email Address"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="jane.doe@example.com"
              autoComplete="email"
              disabled={loading}
            />

            <div className="auth-field-row">
            <PasswordInput
              label="Password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              autoComplete="new-password"
              disabled={loading}
              toggleAriaLabel={{
                show: 'Show password',
                hide: 'Hide password',
              }}
            />

            <PasswordInput
              label="Confirm Password"
              required
              value={confirmPassword}
              onChange={(e) => {
                setConfirmPassword(e.target.value);
                if (!confirmPasswordTouched) {
                  setConfirmPasswordTouched(true);
                }
              }}
              onBlur={() => setConfirmPasswordTouched(true)}
              placeholder="••••••••"
              autoComplete="new-password"
              error={confirmPasswordError}
              helperText={
                passwordsMatch
                  ? '✓ Passwords match'
                  : undefined
              }
              disabled={loading}
              toggleAriaLabel={{
                show: 'Show confirm password',
                hide: 'Hide confirm password',
              }}
            />
            </div>

            {/* Password Requirements Live Feedback */}
            <div aria-live="polite">
              <ul className="auth-requirements" aria-label="Password requirements">
                {passwordRequirements.map((req) => (
                  <li key={req.id} className={req.met ? 'is-met' : undefined}>
                    <span aria-hidden="true">{req.met ? <Check size={14} /> : <Circle size={6} fill="currentColor" />}</span>
                    {req.label}
                  </li>
                ))}
              </ul>
              {isPasswordValid && <span className="sr-only">All requirements met</span>}
            </div>

            <Button
              type="submit"
              className="auth-submit"
              loading={loading}
            >
              {loading ? 'Sending verification code...' : 'Continue'}
            </Button>
          </form>
          ) : (
          <form onSubmit={handleOtpSubmit} className="auth-form" aria-busy={loading}>
            <Input
              label="6-Digit Verification Code"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              required
              className="auth-otp-input"
              value={otp}
              onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
              placeholder="000000"
              disabled={loading}
            />

            <Button
              type="submit"
              className="auth-submit"
              loading={loading}
            >
              {loading ? 'Verifying & creating account...' : 'Verify & create account'}
            </Button>

            <div className="auth-inline-actions">
              <button
                type="button"
                className="auth-text-action"
                onClick={() => {
                  setStep('details');
                  setAuthError(null);
                  setInfoMessage(null);
                }}
                disabled={loading}
              >
                ← Edit details
              </button>
              <button
                type="button"
                className="auth-text-action"
                onClick={handleResendOtp}
                disabled={loading || resendCooldown > 0}
              >
                {resendCooldown > 0 ? `Resend code in ${resendCooldown}s` : 'Resend code'}
              </button>
            </div>
          </form>
          )}

          <div className="auth-switch-account">
            Already have an account? <Link to="/login">Sign in</Link>
          </div>
    </AuthLayout>
  );
};

export default RegisterPage;
