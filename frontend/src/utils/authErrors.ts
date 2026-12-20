import { ApiError, ApiValidationError, RateLimitError } from '../api/errors';

export interface FriendlyAuthError {
  title: string;
  message: string;
  actionLabel?: string;
  actionTo?: string;
}

const FIREBASE_AUTH_ERRORS: Record<string, FriendlyAuthError> = {
  'auth/invalid-credential': {
    title: 'Incorrect email or password',
    message: 'The email address or password you entered is incorrect. Please check your details and try again.',
  },
  'auth/invalid-login-credentials': {
    title: 'Incorrect email or password',
    message: 'The email address or password you entered is incorrect. Please check your details and try again.',
  },
  'auth/wrong-password': {
    title: 'Incorrect email or password',
    message: 'The email address or password you entered is incorrect. Please check your details and try again.',
  },
  'auth/user-not-found': {
    title: 'Incorrect email or password',
    message: 'We could not find an account matching those sign-in details. Please check your email and password.',
  },
  'auth/invalid-email': {
    title: 'Invalid email address',
    message: 'Please enter a valid email address, such as name@example.com.',
  },
  'auth/email-already-in-use': {
    title: 'Account already exists',
    message: 'An account with this email address already exists. Please sign in instead.',
    actionLabel: 'Go to sign in',
    actionTo: '/login',
  },
  'auth/weak-password': {
    title: 'Password is too weak',
    message: 'Please choose a stronger password that meets all four security requirements.',
  },
  'auth/too-many-requests': {
    title: 'Too many attempts',
    message: 'Access has been temporarily paused due to multiple failed attempts. Please wait a moment and try again, or reset your password.',
  },
  'auth/user-disabled': {
    title: 'Account deactivated',
    message: 'This account has been deactivated. Please contact your platform administrator for assistance.',
  },
  'auth/network-request-failed': {
    title: 'Connection problem',
    message: 'Unable to reach the authentication service. Please check your internet connection and try again.',
  },
  'auth/operation-not-allowed': {
    title: 'Sign-in method unavailable',
    message: 'Email and password sign-in is currently unavailable. Please contact support.',
  },
  'auth/requires-recent-login': {
    title: 'Please sign in again',
    message: 'For your security, please sign in again before completing this action.',
  },
};

function extractFirebaseCode(error: unknown): string | null {
  if (!error || typeof error !== 'object') return null;
  const maybeCode = (error as { code?: unknown }).code;
  if (typeof maybeCode === 'string' && maybeCode.startsWith('auth/')) {
    return maybeCode;
  }
  const maybeMessage = (error as { message?: unknown }).message;
  if (typeof maybeMessage === 'string') {
    const match = maybeMessage.match(/\((auth\/[a-z0-9-]+)\)/i);
    if (match) return match[1].toLowerCase();
  }
  return null;
}

function stripPydanticPrefix(msg: string): string {
  return msg.replace(/^Value error,\s*/i, '').trim();
}

export function formatAuthError(error: unknown, fallbackMessage = 'Something went wrong. Please try again.'): FriendlyAuthError {
  if (!error) {
    return { title: 'Unable to continue', message: fallbackMessage };
  }

  const firebaseCode = extractFirebaseCode(error);
  if (firebaseCode) {
    return (
      FIREBASE_AUTH_ERRORS[firebaseCode] || {
        title: 'Sign-in issue',
        message: 'We could not complete authentication with those details. Please check your information and try again.',
      }
    );
  }

  if (error instanceof RateLimitError) {
    const waitMsg = error.retryAfterSeconds
      ? `You have made too many requests. Please wait ${error.retryAfterSeconds} seconds and try again.`
      : error.message;
    return {
      title: 'Please wait a moment',
      message: waitMsg,
    };
  }

  if (error instanceof ApiValidationError) {
    const firstMsg = error.errors?.[0]?.msg ? stripPydanticPrefix(error.errors[0].msg) : error.message;
    return {
      title: 'Please check your details',
      message: firstMsg || 'Some of the information provided is invalid. Please review and try again.',
    };
  }

  if (error instanceof ApiError) {
    const status = error.statusCode;
    if (status === 409) {
      return {
        title: 'Account already exists',
        message: error.message || 'An account with this email already exists. Please sign in instead.',
        actionLabel: 'Go to sign in',
        actionTo: '/login',
      };
    }
    if (status === 401) {
      return {
        title: 'Authentication required',
        message: 'Your session is invalid or has expired. Please sign in again.',
      };
    }
    if (status === 403) {
      return {
        title: 'Access restricted',
        message: error.message || 'You do not have permission to perform this action.',
      };
    }
    if (status === 404) {
      return {
        title: 'Account not found',
        message: error.message || 'We could not find a matching record.',
      };
    }
    if (status >= 500) {
      return {
        title: 'Service temporarily unavailable',
        message: error.message && !error.message.startsWith('HTTP Error')
          ? error.message
          : 'The server could not complete this request right now. Please try again shortly.',
      };
    }
    return {
      title: 'Unable to continue',
      message: error.message && !error.message.startsWith('HTTP Error') ? error.message : fallbackMessage,
    };
  }

  if (error instanceof Error) {
    if (/failed to fetch|networkerror|load failed/i.test(error.message)) {
      return {
        title: 'Connection problem',
        message: 'We could not reach the server. Please check your internet connection and try again.',
      };
    }
    if (/^firebase:/i.test(error.message)) {
      return {
        title: 'Authentication error',
        message: 'We could not sign you in right now. Please check your email and password and try again.',
      };
    }
    return {
      title: 'Unable to continue',
      message: error.message || fallbackMessage,
    };
  }

  if (typeof error === 'string' && error.trim()) {
    return {
      title: 'Unable to continue',
      message: error.trim(),
    };
  }

  return { title: 'Unable to continue', message: fallbackMessage };
}
