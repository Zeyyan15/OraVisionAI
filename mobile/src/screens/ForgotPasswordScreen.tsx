import { Text } from '../components/Typography';
import React, { useEffect, useState } from 'react';
import { Image, Pressable, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { router } from 'expo-router';
import { Feather } from '@expo/vector-icons';
import { api } from '../api';
import { Button, Entrance, Field, Notice, PasswordField, Screen } from '../components/ui';
import { colors, styles } from '../theme';
import { messageOf } from '../utils/consultation';
import { passwordRequirements } from '../utils/password';

type ResetStep = 'email' | 'otp' | 'new_password' | 'done';

export function ForgotPasswordScreen() {
  const [step, setStep] = useState<ResetStep>('email');
  const [email, setEmail] = useState('');
  const [otp, setOtp] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [cooldown, setCooldown] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setTimeout(() => setCooldown((prev) => Math.max(0, prev - 1)), 1000);
    return () => clearTimeout(timer);
  }, [cooldown]);

  const sendOtp = async () => {
    if (busy) return;
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError('Please enter a valid email address.');
      return;
    }
    setBusy(true); setError(null); setInfo(null);
    try {
      const res = await api.sendPasswordResetOtp(email.trim());
      setOtp('');
      setCooldown(res.resend_cooldown_seconds || 45);
      setInfo(res.message);
      setStep('otp');
    } catch (failure) { setError(messageOf(failure)); }
    finally { setBusy(false); }
  };

  const verifyOtp = async () => {
    if (busy) return;
    if (!/^\d{6}$/.test(otp.trim())) {
      setError('Please enter the 6-digit code sent to your email.');
      return;
    }
    setBusy(true); setError(null); setInfo(null);
    try {
      const res = await api.verifyPasswordResetOtp(email.trim(), otp.trim());
      setResetToken(res.reset_token);
      setInfo('Code verified. Choose your new password below.');
      setStep('new_password');
    } catch (failure) { setError(messageOf(failure)); }
    finally { setBusy(false); }
  };

  const resendOtp = async () => {
    if (busy || cooldown > 0) return;
    setBusy(true); setError(null); setInfo(null);
    try {
      const res = await api.sendPasswordResetOtp(email.trim());
      setCooldown(res.resend_cooldown_seconds || 45);
      setInfo('A new verification code has been sent if an account exists for that email.');
    } catch (failure) { setError(messageOf(failure)); }
    finally { setBusy(false); }
  };

  const confirmNewPassword = async () => {
    if (busy) return;
    if (!passwordRequirements(newPassword).every((r) => r.met)) {
      setError('Your new password must meet all four security requirements.');
      return;
    }
    if (newPassword !== confirmation) {
      setError('Passwords do not match.');
      return;
    }
    setBusy(true); setError(null); setInfo(null);
    try {
      const res = await api.confirmPasswordReset(email.trim(), resetToken, newPassword);
      setInfo(res.message);
      setStep('done');
    } catch (failure) { setError(messageOf(failure)); }
    finally { setBusy(false); }
  };

  const headings: Record<ResetStep, { title: string; body: string }> = {
    email: { title: 'Reset your password.', body: 'Enter your email address and we will send a 6-digit verification code.' },
    otp: { title: 'Enter reset code.', body: `Enter the 6-digit verification code sent to ${email.trim()}.` },
    new_password: { title: 'Create new password.', body: 'Set a strong new password for your OraVisionAI account.' },
    done: { title: 'Password updated.', body: 'Your password has been changed. Sign in with your new password.' },
  };

  return (
    <SafeAreaView style={styles.page} edges={['top', 'bottom']}>
      <Screen>
        <Entrance>
          <Image source={require('../../assets/logo.png')} resizeMode="contain" style={{ width: 147, height: 42, alignSelf: 'flex-start', marginBottom: 6 }} accessibilityLabel="OraVisionAI" />
          <View style={{ gap: 9, marginTop: 8 }}>
            <Text style={styles.title}>{headings[step].title}</Text>
            <Text style={styles.body}>{headings[step].body}</Text>
          </View>

          {!!error && <Notice error message={error} />}
          {!!info && !error && <Notice message={info} />}

          {step === 'email' && (
            <>
              <Field
                label="Email address"
                value={email}
                onChangeText={setEmail}
                autoCapitalize="none"
                autoCorrect={false}
                keyboardType="email-address"
                autoComplete="email"
                placeholder="you@example.com"
                editable={!busy}
              />
              <Button label={busy ? 'Sending code...' : 'Send verification code'} onPress={() => void sendOtp()} loading={busy} icon="mail" />
            </>
          )}

          {step === 'otp' && (
            <>
              <Field
                label="6-digit verification code"
                value={otp}
                onChangeText={(val) => setOtp(val.replace(/\D/g, '').slice(0, 6))}
                keyboardType="number-pad"
                maxLength={6}
                autoComplete="one-time-code"
                placeholder="000000"
                editable={!busy}
                style={{ textAlign: 'center', fontSize: 22, fontWeight: '700', letterSpacing: 8 }}
              />
              <Button label={busy ? 'Verifying code...' : 'Verify code'} onPress={() => void verifyOtp()} loading={busy} icon="check" />
              <View style={styles.between}>
                <Pressable disabled={busy} onPress={() => { setStep('email'); setError(null); setInfo(null); }}>
                  <Text style={[styles.caption, { color: colors.teal, fontWeight: '600' }]}>← Change email</Text>
                </Pressable>
                <Pressable disabled={busy || cooldown > 0} onPress={() => void resendOtp()}>
                  <Text style={[styles.caption, { color: cooldown > 0 ? colors.muted : colors.teal, fontWeight: '600' }]}>
                    {cooldown > 0 ? `Resend code in ${cooldown}s` : 'Resend code'}
                  </Text>
                </Pressable>
              </View>
            </>
          )}

          {step === 'new_password' && (
            <>
              <PasswordField label="New password" value={newPassword} onChangeText={setNewPassword} editable={!busy} newPassword />
              <View style={{ gap: 6 }}>
                {passwordRequirements(newPassword).map((r) => (
                  <Text key={r.label} style={[styles.caption, { color: r.met ? colors.teal : colors.muted }]}>
                    {r.met ? '✓' : '○'} {r.label}
                  </Text>
                ))}
              </View>
              <PasswordField label="Confirm new password" value={confirmation} onChangeText={setConfirmation} editable={!busy} newPassword />
              <Button label={busy ? 'Updating password...' : 'Set new password'} onPress={() => void confirmNewPassword()} loading={busy} icon="lock" />
            </>
          )}

          {step === 'done' && (
            <Button label="Sign in with new password" onPress={() => router.replace('/login')} icon="arrow-right" />
          )}

          <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 7, marginTop: 8 }}>
            <Text style={styles.caption}>Remembered your password?</Text>
            <Pressable accessibilityRole="link" onPress={() => router.replace('/login')}>
              <Text style={[styles.caption, { color: colors.teal, fontWeight: '600' }]}>Back to sign in →</Text>
            </Pressable>
          </View>
          <View style={[styles.row, { justifyContent: 'center', marginTop: 10 }]}>
            <Feather name="shield" size={13} color={colors.muted} />
            <Text style={styles.caption}>Technology to support you. Professionals to guide you.</Text>
          </View>
        </Entrance>
      </Screen>
    </SafeAreaView>
  );
}
