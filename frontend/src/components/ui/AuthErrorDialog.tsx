import React, { useEffect } from 'react';
import { createPortal } from 'react-dom';
import { Link } from 'react-router-dom';
import { AlertCircle, X } from 'lucide-react';
import { FriendlyAuthError } from '../../utils/authErrors';

export interface AuthErrorDialogProps {
  error: FriendlyAuthError | null;
  onClose: () => void;
  secondaryAction?: {
    label: string;
    to: string;
  };
}

export const AuthErrorDialog: React.FC<AuthErrorDialogProps> = ({
  error,
  onClose,
  secondaryAction,
}) => {
  useEffect(() => {
    if (!error) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    window.addEventListener('keydown', handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [error, onClose]);

  if (!error || typeof document === 'undefined') return null;

  const action =
    error.actionTo && error.actionLabel
      ? { label: error.actionLabel, to: error.actionTo }
      : secondaryAction;

  return createPortal(
    <div
      role="alertdialog"
      aria-modal="true"
      aria-labelledby="auth-error-title"
      aria-describedby="auth-error-desc"
      onClick={onClose}
      className="fixed inset-0 z-[100] flex min-h-screen w-screen items-center justify-center bg-[#0f2927]/50 p-4 backdrop-blur-[4px]"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="relative w-full max-w-[420px] overflow-hidden rounded-3xl border border-[#dce8e3] bg-white shadow-[0_24px_64px_-16px_rgba(15,41,39,0.28)]"
        style={{ fontFamily: "'Plus Jakarta Sans', 'Inter', sans-serif" }}
      >
        <div className="h-1.5 w-full bg-gradient-to-r from-[#e05b71] via-[#ef7a8c] to-[#f4a3af]" />

        <button
          type="button"
          onClick={onClose}
          aria-label="Close error message"
          className="absolute right-4 top-5 flex h-8 w-8 items-center justify-center rounded-full text-[#6f827a] transition-colors hover:bg-[#eef8f7] hover:text-[#173d3b]"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="px-7 pb-7 pt-8 text-center">
          <div className="mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-[#fff1f3] text-[#d94862] ring-1 ring-[#f9d0d7]">
            <AlertCircle className="h-7 w-7" strokeWidth={1.9} />
          </div>

          <h2
            id="auth-error-title"
            className="text-[20px] font-semibold leading-snug tracking-[-0.02em] text-[#173d3b]"
          >
            {error.title}
          </h2>

          <p
            id="auth-error-desc"
            className="mx-auto mt-2.5 max-w-[330px] text-[14px] leading-relaxed text-[#5a6f6b]"
          >
            {error.message}
          </p>

          <div className="mt-7 flex flex-col gap-2.5">
            <button
              type="button"
              autoFocus
              onClick={onClose}
              className="inline-flex h-11 w-full items-center justify-center rounded-xl bg-[#087f75] px-5 text-[14px] font-semibold text-white shadow-[0_8px_20px_-6px_rgba(8,127,117,0.45)] transition-colors hover:bg-[#076c63] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#12b5a6]"
            >
              Try again
            </button>

            {action && (
              <Link
                to={action.to}
                onClick={onClose}
                className="inline-flex h-10 w-full items-center justify-center rounded-xl border border-[#dce8e3] bg-[#f7fbfa] px-4 text-[13.5px] font-medium text-[#173d3b] transition-colors hover:bg-[#eef8f7]"
              >
                {action.label}
              </Link>
            )}
          </div>
        </div>
      </div>
    </div>,
    document.body,
  );
};

export default AuthErrorDialog;
