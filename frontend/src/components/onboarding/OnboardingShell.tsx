/**
 * OraVisionAI — Shared onboarding layout: page frame, step cards and success screen.
 */

import React from 'react';
import { ArrowLeft, ArrowRight, Check, LogOut, LucideIcon } from 'lucide-react';
import { Alert } from '../ui/Alert';
import { Button } from '../ui/Button';
import logo from '../../assets/logo.png';
import { Stepper } from './useStepper';
import './Onboarding.css';

export interface OnboardingStep {
  title: string;
  icon: LucideIcon;
  hint: string;
}

export function OnboardingPage({ children, onSignOut, busy = false }: { children: React.ReactNode; onSignOut: () => void; busy?: boolean }) {
  return (
    <div className="ob-page">
      <header className="ob-header">
        <img src={logo} alt="OraVisionAI" />
        <button type="button" onClick={onSignOut} disabled={busy}><LogOut size={15} aria-hidden="true" /> Sign out</button>
      </header>
      <main className="ob-main">{children}</main>
    </div>
  );
}

export function OnboardingLoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="ob-load-error">
      <Alert variant="danger">{message}</Alert>
      <Button onClick={onRetry}>Try again</Button>
    </div>
  );
}

export function OnboardingDone({ title, text, onOpen }: { title: string; text: string; onOpen: () => void }) {
  return (
    <section className="ob-done" role="status">
      <span className="ob-done-badge" aria-hidden="true">
        <Check size={44} strokeWidth={2.5} />
        {Array.from({ length: 10 }, (_, index) => <i key={index} style={{ '--angle': `${index * 36}deg` } as React.CSSProperties} />)}
      </span>
      <h1>{title}</h1>
      <p>{text}</p>
      <Button className="ob-next" rightIcon={ArrowRight} onClick={onOpen}>Open dashboard</Button>
    </section>
  );
}

interface OnboardingCardsProps {
  /** The last step is the review card. */
  steps: readonly OnboardingStep[];
  stepper: Stepper;
  greeting: string;
  label: string;
  submitLabel: string;
  saving: boolean;
  saveError: string | null;
  notice?: React.ReactNode;
  onSubmit: (event: React.FormEvent) => void;
  children: React.ReactNode;
}

export function OnboardingCards({ steps, stepper, greeting, label, submitLabel, saving, saveError, notice, onSubmit, children }: OnboardingCardsProps) {
  const { step, furthestStep, direction, returnToReview, goTo, headingRef, cardRef } = stepper;
  const reviewStep = steps.length - 1;
  const percent = Math.round((step / reviewStep) * 100);
  const StepIcon = steps[step].icon;

  return (
    <div className="ob-shell">
      <nav className="ob-rail" aria-label={`${label} steps`}>
        <p>{greeting}</p>
        <ol>
          {steps.map(({ title, icon: Icon }, index) => {
            const done = index < furthestStep && index !== step;
            return (
              <li key={title} className={index === step ? 'is-current' : done ? 'is-done' : undefined}>
                <button type="button" disabled={saving || index > furthestStep} aria-current={index === step ? 'step' : undefined} onClick={() => goTo(index)}>
                  <span aria-hidden="true">{done ? <Check size={14} strokeWidth={3} /> : <Icon size={14} />}</span>
                  {title}
                </button>
              </li>
            );
          })}
        </ol>
      </nav>
      <form ref={cardRef} className="ob-card" onSubmit={onSubmit} noValidate>
        <div className="ob-progress">
          <span>Step {step + 1} of {steps.length}</span>
          <div role="progressbar" aria-label={`${label} progress`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}>
            <span style={{ width: `${Math.max(percent, 4)}%` }} />
          </div>
          <strong key={percent}>{percent}%</strong>
        </div>
        <div className={`ob-slide is-${direction}`} key={step}>
          <div className="ob-heading">
            <span className="ob-icon" aria-hidden="true"><StepIcon size={24} strokeWidth={1.7} /></span>
            <div>
              <h1 ref={headingRef} tabIndex={-1}>{steps[step].title}</h1>
              <p className="ob-hint">{steps[step].hint}</p>
            </div>
          </div>
          <div className="ob-fields">
            {notice}
            {children}
          </div>
        </div>
        {saveError && <Alert variant="danger" className="ob-save-error">{saveError}</Alert>}
        <footer className="ob-actions">
          {step > 0 && (
            <button type="button" className="ob-back" disabled={saving} onClick={() => goTo(step - 1)}><ArrowLeft size={16} aria-hidden="true" /> Back</button>
          )}
          <Button type="submit" className="ob-next" loading={saving} rightIcon={step === reviewStep ? Check : ArrowRight}>
            {step === reviewStep ? (saving ? 'Saving…' : submitLabel) : returnToReview ? 'Back to review' : 'Continue'}
          </Button>
        </footer>
      </form>
    </div>
  );
}

export function OnboardingReview({ sections, disabled, onEdit }: {
  sections: { title: string; rows: [string, string][] }[];
  disabled: boolean;
  onEdit: (index: number) => void;
}) {
  return (
    <div className="ob-review">
      {sections.map(({ title, rows }, index) => (
        <section key={title}>
          <header>
            <h2>{title}</h2>
            <button type="button" disabled={disabled} onClick={() => onEdit(index)} aria-label={`Edit ${title}`}>Edit</button>
          </header>
          <dl>{rows.map(([term, value]) => <div key={term}><dt>{term}</dt><dd>{value}</dd></div>)}</dl>
        </section>
      ))}
    </div>
  );
}
