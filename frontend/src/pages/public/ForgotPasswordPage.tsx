/**
 * OraVisionAI — Forgot Password & Reset Page
 *
 * 3-step Resend OTP password reset flow:
 * 1. Request a 6-digit OTP by email
 * 2. Verify the 6-digit OTP to obtain a single-use reset token
 * 3. Set and confirm a new password meeting all security requirements
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, Circle } from 'lucide-react';
import {
  confirmPasswordReset,
  sendPasswordResetOtp,
  verifyPasswordResetOtp,
} from '../../api/endpoints';
import { AuthLayout } from '../../components/layout/AuthLayout';
import { Input } from '../../components/ui/Input';
import { PasswordInput } from '../../components/ui/PasswordInput';
import { Button } from '../../components/ui/Button';
import { Alert } from '../../components/ui/Alert';
import { getPasswordRequirements } from '../../utils/password';

type ResetStep = 'email' | 'otp' | 'new_password' | 'done';

export const ForgotPasswordPage: React.FC = () => {
  const [step, setStep] = useState<ResetStep>('email');
  const [email, setEmail] = useState('');
  const [otp, setOtp] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [confirmTouched, setConfirmTouched] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = window.setTimeout(() => setResendCooldown((prev) => Math.max(0, prev - 1)), 1000);
    return () => window.clearTimeout(timer);
  }, [resendCooldown]);

  const passwordRequirements = getPasswordRequirements(newPassword);
  const isPasswordValid = passwordRequirements.every((r) => r.met);
  const passwordsMatch = newPassword.length > 0 && confirmPassword.length > 0 && newPassword === confirmPassword;
  const confirmError =
    confirmTouched && confirmPassword.length > 0 && newPassword !== confirmPassword
      ? 'Passwords do not match.'
      : undefined;

  const handleSendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    setErrorMessage(null);
    setInfoMessage(null);

    if (!email.trim()) {
      setErrorMessage('Please enter your email address.');
      return;
    }

    setLoading(true);
    try {
      const res = await sendPasswordResetOtp({ email: email.trim() });
      setOtp('');
      setResendCooldown(res.resend_cooldown_seconds || 45);
      setInfoMessage(res.message);
      setStep('otp');
    } catch (err: any) {
      setErrorMessage(err?.message || 'Could not send reset code. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    setErrorMessage(null);
    setInfoMessage(null);

    if (!/^\d{6}$/.test(otp.trim())) {
      setErrorMessage('Please enter the 6-digit code sent to your email.');
      return;
    }

    setLoading(true);
    try {
      const res = await verifyPasswordResetOtp({ email: email.trim(), otp: otp.trim() });
      setResetToken(res.reset_token);
      setInfoMessage('Code verified. Choose a new password below.');
      setStep('new_password');
    } catch (err: any) {
      setErrorMessage(err?.message || 'Invalid verification code. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleResendOtp = async () => {
    if (loading || resendCooldown > 0) return;
    setErrorMessage(null);
    setInfoMessage(null);
    setLoading(true);
    try {
      const res = await sendPasswordResetOtp({ email: email.trim() });
      setResendCooldown(res.resend_cooldown_seconds || 45);
      setInfoMessage('A new verification code has been sent if an account exists for that email.');
    } catch (err: any) {
      setErrorMessage(err?.message || 'Could not resend verification code.');
    } finally {
      setLoading(false);
    }
  };

  const handleConfirmPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    setErrorMessage(null);
    setInfoMessage(null);
    setConfirmTouched(true);

    if (!isPasswordValid) {
      setErrorMessage('Password must satisfy all 4 security requirements.');
      return;
    }

    if (newPassword !== confirmPassword) {
      setErrorMessage('Passwords do not match.');
      return;
    }

    setLoading(true);
    try {
      const res = await confirmPasswordReset({
        email: email.trim(),
        reset_token: resetToken,
        new_password: newPassword,
      });
      setInfoMessage(res.message);
      setStep('done');
    } catch (err: any) {
      setErrorMessage(err?.message || 'Could not update your password. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const headings: Record<ResetStep, { title: string; subtitle: string }> = {
    email: {
      title: 'Reset your password',
      subtitle: 'Enter your email address and we will send you a 6-digit verification code.',
    },
    otp: {
      title: 'Enter reset code',
      subtitle: `Enter the 6-digit verification code sent to ${email.trim()}.`,
    },
    new_password: {
      title: 'Create new password',
      subtitle: 'Choose a strong password for your OraVisionAI account.',
    },
    done: {
      title: 'Password updated',
      subtitle: 'Your password has been reset. You can now sign in.',
    },
  };

  return (
    <AuthLayout>
      <div className="auth-form-heading">
        <h1>{headings[step].title}</h1>
        <p>{headings[step].subtitle}</p>
      </div>

      {errorMessage && (
        <Alert variant="danger" className="auth-alert" onClose={() => setErrorMessage(null)}>
          {errorMessage}
        </Alert>
      )}
      {infoMessage && !errorMessage && (
        <Alert
          variant={step === 'done' ? 'success' : 'info'}
          className="auth-alert"
          onClose={step === 'done' ? undefined : () => setInfoMessage(null)}
        >
          {infoMessage}
        </Alert>
      )}

      {step === 'email' && (
        <form onSubmit={handleSendOtp} className="auth-form" aria-busy={loading}>
          <Input
            label="Email Address"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="user@example.com"
            autoComplete="email"
            disabled={loading}
          />
          <Button type="submit" className="auth-submit" loading={loading}>
            {loading ? 'Sending code...' : 'Send verification code'}
          </Button>
        </form>
      )}

      {step === 'otp' && (
        <form onSubmit={handleVerifyOtp} className="auth-form" aria-busy={loading}>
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

          <Button type="submit" className="auth-submit" loading={loading}>
            {loading ? 'Verifying code...' : 'Verify code'}
          </Button>

          <div className="auth-inline-actions">
            <button
              type="button"
              className="auth-text-action"
              onClick={() => {
                setStep('email');
                setErrorMessage(null);
                setInfoMessage(null);
              }}
              disabled={loading}
            >
              ← Change email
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

      {step === 'new_password' && (
        <form onSubmit={handleConfirmPassword} className="auth-form" aria-busy={loading}>
          <PasswordInput
            label="New Password"
            required
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            placeholder="••••••••"
            autoComplete="new-password"
            disabled={loading}
            toggleAriaLabel={{ show: 'Show new password', hide: 'Hide new password' }}
          />
          <PasswordInput
            label="Confirm New Password"
            required
            value={confirmPassword}
            onChange={(e) => {
              setConfirmPassword(e.target.value);
              if (!confirmTouched) setConfirmTouched(true);
            }}
            onBlur={() => setConfirmTouched(true)}
            placeholder="••••••••"
            autoComplete="new-password"
            error={confirmError}
            helperText={passwordsMatch ? '✓ Passwords match' : undefined}
            disabled={loading}
            toggleAriaLabel={{ show: 'Show confirm password', hide: 'Hide confirm password' }}
          />

          <div aria-live="polite">
            <ul className="auth-requirements" aria-label="Password requirements">
              {passwordRequirements.map((req) => (
                <li key={req.id} className={req.met ? 'is-met' : undefined}>
                  <span aria-hidden="true">
                    {req.met ? <Check size={14} /> : <Circle size={6} fill="currentColor" />}
                  </span>
                  {req.label}
                </li>
              ))}
            </ul>
            {isPasswordValid && <span className="sr-only">All requirements met</span>}
          </div>

          <Button type="submit" className="auth-submit" loading={loading}>
            {loading ? 'Updating password...' : 'Set new password'}
          </Button>
        </form>
      )}

      {step === 'done' && (
        <div className="auth-form">
          <Link to="/login" className="auth-submit inline-flex items-center justify-center rounded-lg px-4 py-2.5 text-center font-bold text-white" style={{ background: '#087f75' }}>
            Sign in with new password
          </Link>
        </div>
      )}

      <div className="auth-switch-account">
        Remembered your password? <Link to="/login">Sign in</Link>
      </div>
    </AuthLayout>
  );
};

export default ForgotPasswordPage;
