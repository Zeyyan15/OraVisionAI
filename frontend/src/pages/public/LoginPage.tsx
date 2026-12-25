/**
 * OraVisionAI — Login Page
 * Email/password baseline authentication matching frozen backend contract.
 */

import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../hooks/useAuth';
import { AuthLayout } from '../../components/layout/AuthLayout';
import { Input } from '../../components/ui/Input';
import { PasswordInput } from '../../components/ui/PasswordInput';
import { Button } from '../../components/ui/Button';
import { AuthErrorDialog } from '../../components/ui/AuthErrorDialog';
import { formatAuthError, FriendlyAuthError } from '../../utils/authErrors';

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [authError, setAuthError] = useState<FriendlyAuthError | null>(null);

  const from = (location.state as any)?.from?.pathname;

  const isPathAllowedForRole = (path: string, role: string): boolean => {
    if (!path || typeof path !== 'string') return false;
    if (['/unauthorized', '/deactivated', '/login', '/register', '/'].includes(path)) {
      return false;
    }
    if (role === 'admin') return path.startsWith('/admin');
    if (role === 'dentist') return path.startsWith('/dentist');
    if (role === 'patient') return path.startsWith('/patient');
    return false;
  };

  const getRoleDashboard = (role: string): string => {
    if (role === 'admin') return '/admin/dashboard';
    if (role === 'dentist') return '/dentist/dashboard';
    if (role === 'patient') return '/patient/dashboard';
    return '/unauthorized';
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    setAuthError(null);
    setLoading(true);

    try {
      const profile = await login(email, password);
      // Determine redirection target strictly by authoritative profile role
      if (from && isPathAllowedForRole(from, profile.role)) {
        navigate(from, { replace: true });
      } else {
        navigate(getRoleDashboard(profile.role), { replace: true });
      }
    } catch (err: any) {
      setAuthError(formatAuthError(err, 'The email address or password you entered is incorrect.'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout>
          <AuthErrorDialog
            error={authError}
            onClose={() => setAuthError(null)}
            secondaryAction={{ label: 'Reset password', to: '/forgot-password' }}
          />
          <div className="auth-form-heading">
            <h1>Sign in</h1>
            <p>Welcome back! Please sign in to continue.</p>
          </div>

          <form onSubmit={handleSubmit} className="auth-form" aria-busy={loading}>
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
            <PasswordInput
              label="Password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              autoComplete="current-password"
              disabled={loading}
            />

            <div className="auth-forgot-row">
              <Link to="/forgot-password" className="auth-forgot-link">
                Forgot password?
              </Link>
            </div>

            <Button
              type="submit"
              className="auth-submit"
              loading={loading}
            >
              {loading ? 'Signing you in...' : 'Sign in'}
            </Button>
          </form>

          <div className="auth-switch-account">
            Don't have an account? <Link to="/register">Sign up</Link>
          </div>
    </AuthLayout>
  );
};

export default LoginPage;
