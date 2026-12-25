/**
 * OraVisionAI — Patient Onboarding Guard
 *
 * Sends patients with missing details to onboarding before any patient page opens.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Navigate } from 'react-router-dom';
import { getMyPatientProfile, isPatientProfileComplete } from '../api/patientEndpoints';
import { LoadingSkeleton } from '../components/feedback/LoadingSkeleton';
import { Alert } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { useAuth } from '../hooks/useAuth';

export function OnboardingGate({ children }: { children: React.ReactNode }) {
  const { logout } = useAuth();
  const [status, setStatus] = useState<'checking' | 'complete' | 'incomplete' | 'error'>('checking');

  const check = useCallback(async () => {
    setStatus('checking');
    try {
      const profile = await getMyPatientProfile();
      setStatus(isPatientProfileComplete(profile) ? 'complete' : 'incomplete');
    } catch (error) {
      console.error('Failed to check patient profile:', error);
      setStatus('error');
    }
  }, []);

  useEffect(() => {
    void check();
  }, [check]);

  if (status === 'complete') return <>{children}</>;
  if (status === 'incomplete') return <Navigate to="/patient/onboarding" replace />;

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 p-6" aria-busy={status === 'checking'}>
      {status === 'checking' ? (
        <LoadingSkeleton variant="card" count={2} />
      ) : (
        <div className="max-w-md space-y-4">
          <Alert variant="danger">We could not load your profile. Please check your connection and try again.</Alert>
          <div className="flex gap-3">
            <Button onClick={() => void check()}>Try again</Button>
            <Button variant="outline" onClick={() => void logout()}>Sign out</Button>
          </div>
        </div>
      )}
    </div>
  );
}
