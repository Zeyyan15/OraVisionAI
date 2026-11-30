/**
 * OraVisionAI — Registration Page
 *
 * Registration Role Invariant:
 * Only 'patient' or 'dentist' roles are selectable.
 * 'admin' is strictly forbidden and never exposed.
 * Dentist registration is server-authoritative and enters 'pending verification' status.
 */

import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Stethoscope, User as UserIcon, Check, Circle, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { AuthLayout } from '../../components/layout/AuthLayout';
import { Input } from '../../components/ui/Input';
import { PasswordInput } from '../../components/ui/PasswordInput';
import { Button } from '../../components/ui/Button';
import { Alert } from '../../components/ui/Alert';

export const RegisterPage: React.FC = () => {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [role, setRole] = useState<'patient' | 'dentist'>('patient');
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [confirmPasswordTouched, setConfirmPasswordTouched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const passwordRequirements = [
    {
      id: 'length',
      label: 'At least 8 characters',
      met: password.length >= 8,
    },
    {
      id: 'uppercase',
      label: 'One uppercase letter',
      met: /[A-Z]/.test(password),
    },
    {
      id: 'number',
      label: 'One number',
      met: /[0-9]/.test(password),
    },
    {
      id: 'special',
      label: 'One special character',
      met: /[^A-Za-z0-9]/.test(password),
    },
  ];

  const isPasswordValid = passwordRequirements.every((r) => r.met);
  const passwordsMatch = password.length > 0 && confirmPassword.length > 0 && password === confirmPassword;
  const confirmPasswordError =
    confirmPasswordTouched && confirmPassword.length > 0 && password !== confirmPassword
      ? 'Passwords do not match.'
      : undefined;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    setErrorMessage(null);
    setConfirmPasswordTouched(true);

    if (!firstName.trim() || !lastName.trim() || !email.trim()) {
      setErrorMessage('Please fill in all required registration fields.');
      return;
    }

    if (!isPasswordValid) {
      setErrorMessage('Password must satisfy all 4 security requirements.');
      return;
    }

    if (password !== confirmPassword) {
      setErrorMessage('Passwords do not match.');
      return;
    }

    setLoading(true);

    try {
      const profile = await register(email, password, role, firstName, lastName);
      if (profile.role === 'dentist') {
        navigate('/dentist/dashboard', { replace: true });
      } else {
        navigate('/patient/dashboard', { replace: true });
      }
    } catch (err: any) {
      setErrorMessage(err?.message || 'Registration failed. Please check your inputs.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout>
          <div className="auth-form-heading">
            <h1>Create your account</h1>
            <p>Please fill in your details to get started.</p>
          </div>
          {errorMessage && (
            <Alert variant="danger" className="auth-alert" onClose={() => setErrorMessage(null)}>
              {errorMessage}
            </Alert>
          )}

          <form onSubmit={handleSubmit} className="auth-form auth-register-form" aria-busy={loading}>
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
              {loading ? 'Creating your account...' : 'Create account'}
            </Button>
          </form>

          <div className="auth-switch-account">
            Already have an account? <Link to="/login">Sign in</Link>
          </div>
    </AuthLayout>
  );
};

export default RegisterPage;
