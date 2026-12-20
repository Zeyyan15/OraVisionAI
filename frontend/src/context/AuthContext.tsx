/**
 * OraVisionAI — Authentication Context & Session Management
 *
 * Features:
 * - Email/password baseline authentication
 * - Real-time Firebase Auth state listener
 * - Automatic PostgreSQL User synchronization (/api/users/me)
 * - Server-authoritative role binding (patient | dentist | admin)
 * - Deactivated user state capture
 */

import React, { createContext, useEffect, useState, useCallback, useMemo, useRef } from 'react';
import {
  User as FirebaseUser,
  signInWithEmailAndPassword,
  createUserWithEmailAndPassword,
  signOut,
  onAuthStateChanged,
  updateProfile as updateFirebaseProfile,
} from 'firebase/auth';
import { auth } from '../config/firebase';
import {
  getCurrentUserProfile,
  OtpSentResponse,
  sendRegistrationOtp as sendRegistrationOtpApi,
  syncUserProfile,
  verifyRegistrationOtp as verifyRegistrationOtpApi,
} from '../api/endpoints';
import { ApiError } from '../api/errors';
import { formatAuthError } from '../utils/authErrors';
import { UserResponse } from '../types/api';

export interface AuthContextType {
  firebaseUser: FirebaseUser | null;
  userProfile: UserResponse | null;
  loading: boolean;
  error: string | null;
  login: (email: string, pass: string) => Promise<UserResponse>;
  register: (email: string, pass: string, role: 'patient' | 'dentist', firstName: string, lastName: string) => Promise<UserResponse>;
  sendRegistrationOtp: (email: string, firstName?: string, lastName?: string) => Promise<OtpSentResponse>;
  completeRegistrationWithOtp: (
    email: string,
    otp: string,
    pass: string,
    role: 'patient' | 'dentist',
    firstName: string,
    lastName: string,
  ) => Promise<UserResponse>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<UserResponse | null>;
}

export const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [firebaseUser, setFirebaseUser] = useState<FirebaseUser | null>(null);
  const [userProfile, setUserProfile] = useState<UserResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const isRegisteringRef = useRef<boolean>(false);

  const fetchProfile = useCallback(async (throwOnError = false): Promise<UserResponse | null> => {
    try {
      const profile = await getCurrentUserProfile();
      setUserProfile(profile);
      setError(null);
      return profile;
    } catch (err: unknown) {
      console.error('Failed to sync application user profile:', err);
      setUserProfile(null);
      const message = err instanceof ApiError
        ? err.message
        : 'We could not reach the account service. Please try again shortly.';
      setError(message);
      if (throwOnError) throw new Error(message);
      return null;
    }
  }, []);

  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, async (user) => {
      setFirebaseUser(user);
      if (user) {
        if (!isRegisteringRef.current) {
          await fetchProfile();
        }
      } else {
        setUserProfile(null);
      }
      setLoading(false);
    });

    return () => unsubscribe();
  }, [fetchProfile]);

  const login = async (email: string, pass: string): Promise<UserResponse> => {
    setLoading(true);
    setError(null);
    try {
      const cred = await signInWithEmailAndPassword(auth, email, pass);
      setFirebaseUser(cred.user);
      const profile = await fetchProfile(true);
      if (!profile) {
        throw new Error('We could not load your account. Please try again shortly.');
      }
      return profile;
    } catch (err: any) {
      const friendly = formatAuthError(err, 'Login failed. Please check your credentials.');
      setError(friendly.message);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const register = async (
    email: string,
    pass: string,
    requestedRole: 'patient' | 'dentist',
    firstName: string,
    lastName: string,
  ): Promise<UserResponse> => {
    isRegisteringRef.current = true;
    setLoading(true);
    setError(null);
    try {
      // 1. Create user in Firebase Auth
      const cred = await createUserWithEmailAndPassword(auth, email, pass);
      if (cred.user) {
        const displayName = `${firstName} ${lastName}`.trim();
        await updateFirebaseProfile(cred.user, { displayName });
      }
      // 2. Synchronize to PostgreSQL with explicit requestedRole
      const profile = await syncUserProfile({
        role: requestedRole,
        first_name: firstName,
        last_name: lastName,
      });
      setUserProfile(profile);
      return profile;
    } catch (err: any) {
      const friendly = formatAuthError(err, 'Registration failed.');
      setError(friendly.message);
      throw err;
    } finally {
      isRegisteringRef.current = false;
      setLoading(false);
    }
  };

  const sendRegistrationOtp = async (
    email: string,
    firstName?: string,
    lastName?: string,
  ): Promise<OtpSentResponse> => {
    setError(null);
    return await sendRegistrationOtpApi({
      email: email.trim(),
      first_name: firstName?.trim(),
      last_name: lastName?.trim(),
    });
  };

  const completeRegistrationWithOtp = async (
    email: string,
    otp: string,
    pass: string,
    requestedRole: 'patient' | 'dentist',
    firstName: string,
    lastName: string,
  ): Promise<UserResponse> => {
    isRegisteringRef.current = true;
    setLoading(true);
    setError(null);
    try {
      const normalizedEmail = email.trim();
      const createdProfile = await verifyRegistrationOtpApi({
        email: normalizedEmail,
        otp: otp.trim(),
        password: pass,
        role: requestedRole,
        first_name: firstName.trim(),
        last_name: lastName.trim(),
      });
      const cred = await signInWithEmailAndPassword(auth, normalizedEmail, pass);
      setFirebaseUser(cred.user);
      const profile = (await fetchProfile(true)) || createdProfile;
      setUserProfile(profile);
      return profile;
    } catch (err: any) {
      const friendly = formatAuthError(err, 'Verification failed.');
      setError(friendly.message);
      throw err;
    } finally {
      isRegisteringRef.current = false;
      setLoading(false);
    }
  };

  const logout = async () => {
    setLoading(true);
    try {
      await signOut(auth);
      setFirebaseUser(null);
      setUserProfile(null);
      setError(null);
    } finally {
      setLoading(false);
    }
  };

  const value = useMemo(
    () => ({
      firebaseUser,
      userProfile,
      loading,
      error,
      login,
      register,
      sendRegistrationOtp,
      completeRegistrationWithOtp,
      logout,
      refreshProfile: fetchProfile,
    }),
    [firebaseUser, userProfile, loading, error, fetchProfile],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
