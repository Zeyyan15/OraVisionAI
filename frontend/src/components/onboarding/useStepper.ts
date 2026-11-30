/**
 * OraVisionAI — Card-by-card navigation state shared by the onboarding pages.
 */

import { useEffect, useRef, useState } from 'react';

export function useStepper(ready: boolean, onNavigate: () => void) {
  const headingRef = useRef<HTMLHeadingElement>(null);
  const cardRef = useRef<HTMLFormElement>(null);
  const [step, setStep] = useState(0);
  const [furthestStep, setFurthestStep] = useState(0);
  const [direction, setDirection] = useState<'forward' | 'back'>('forward');
  const [returnToReview, setReturnToReview] = useState(false);

  useEffect(() => {
    if (ready) headingRef.current?.focus();
  }, [step, ready]);

  const goTo = (target: number) => {
    onNavigate();
    setDirection(target < step ? 'back' : 'forward');
    setFurthestStep((previous) => Math.max(previous, target));
    setStep(target);
  };

  /** A short shake draws the eye to the missing answers. */
  const shake = () => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    cardRef.current?.animate(
      [0, -9, 8, -5, 3, 0].map((x) => ({ transform: `translateX(${x}px)` })),
      { duration: 380, easing: 'ease-out' },
    );
  };

  return { step, furthestStep, direction, returnToReview, setReturnToReview, goTo, shake, headingRef, cardRef };
}

export type Stepper = ReturnType<typeof useStepper>;
