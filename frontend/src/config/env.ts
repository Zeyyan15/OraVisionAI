/**
 * OraVisionAI — Frontend Environment Configuration
 * Validates and exposes client-safe environment variables.
 */

export interface AppConfig {
  apiBaseUrl: string;
  androidApkUrl: string;
  firebase: {
    apiKey: string;
    authDomain: string;
    projectId: string;
    storageBucket: string;
    messagingSenderId: string;
    appId: string;
  };
}

export const env: AppConfig = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
  // Host the signed APK at this URL (Vercel public asset or an object-storage URL).
  androidApkUrl:
    import.meta.env.VITE_ANDROID_APK_URL ||
    'https://expo.dev/accounts/mursaleen2312132/projects/oravision-ai/builds/56891a13-35af-4dd6-8a60-d2871b3ce9c7',
  firebase: {
    apiKey: import.meta.env.VITE_FIREBASE_API_KEY || 'demo-api-key',
    authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN || 'oravision-ai.firebaseapp.com',
    projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID || 'oravision-ai',
    storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET || 'oravision-ai.appspot.com',
    messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID || '1234567890',
    appId: import.meta.env.VITE_FIREBASE_APP_ID || '1:1234567890:web:demo-app-id',
  },
};
